#!/usr/bin/env python3
import os
import sys
import json
import time
import signal
import logging
from typing import Dict, Any

from unifi_api import UniFiAPI, UniFiAPIException
from mqtt_publisher import MQTTPublisher
from presence_engine import PresenceEngine

# Global flag for graceful shutdown
running = True
reload_requested = False

def signal_handler(signum, frame):
    global running
    logging.getLogger('Daemon').info(f"Received signal {signum}, initiating shutdown...")
    running = False

def reload_handler(signum, frame):
    global reload_requested
    logging.getLogger('Daemon').info(f"Received signal {signum}, requesting config reload...")
    reload_requested = True

def get_loxberry_paths() -> Dict[str, str]:
    """Retrieve LoxBerry directory paths from environment or derive from script location."""
    # Derive from script location: script is in LBHOMEDIR/bin/plugins/PLUGINNAME/
    script_dir = os.path.dirname(os.path.abspath(__file__))
    plugin_name = os.path.basename(script_dir)
    lbhome = os.path.dirname(os.path.dirname(os.path.dirname(script_dir)))

    paths = {
        'LBPLOGDIR': os.environ.get('LBPLOGDIR', os.path.join(lbhome, 'log', 'plugins', plugin_name)),
        'LBPCONFIGDIR': os.environ.get('LBPCONFIGDIR', os.path.join(lbhome, 'config', 'plugins', plugin_name)),
        'LBPDATADIR': os.environ.get('LBPDATADIR', os.path.join(lbhome, 'data', 'plugins', plugin_name)),
    }
    
    # Ensure directories exist
    for path in paths.values():
        os.makedirs(path, exist_ok=True)
        
    return paths

def setup_logger(log_dir: str, log_level: int = logging.INFO) -> logging.Logger:
    """Configure python logging to write to LoxBerry log folder."""
    logger = logging.getLogger()
    logger.setLevel(log_level)
    logger.handlers.clear()  # Prevent duplicate handlers
    
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    
    # File handler
    log_file = os.path.join(log_dir, 'daemon.log')
    file_handler = logging.FileHandler(log_file)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    return logger

def acquire_lock(data_dir: str):
    """Ensure only one daemon instance runs at a time."""
    lock_file = os.path.join(data_dir, 'daemon.lock')
    try:
        import fcntl
        f = open(lock_file, 'w')
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return f
    except ImportError:
        # Fallback on non-POSIX (Windows during test)
        return None
    except (IOError, BlockingIOError):
        logging.getLogger('Daemon').critical("Another instance of daemon.py is already running. Exiting.")
        sys.exit(0)

def map_loxberry_loglevel(lb_level: int) -> int:
    """Map LoxBerry log levels to Python logging levels."""
    # LoxBerry: 0=off, 3=error, 4=warning, 6=info, 7=debug
    mapping = {
        0: logging.CRITICAL,  # Off isn't really supported, so CRITICAL is close
        3: logging.ERROR,
        4: logging.WARNING,
        5: logging.INFO,
        6: logging.INFO,
        7: logging.DEBUG
    }
    return mapping.get(int(lb_level), logging.INFO)

def load_config(config_dir: str) -> Dict[str, Any]:
    """Load configuration from plugin.json."""
    config_path = os.path.join(config_dir, 'plugin.json')
    try:
        with open(config_path, 'r') as f:
            return json.load(f)
    except Exception as e:
        logging.getLogger('Daemon').error(f"Failed to load config {config_path}: {e}")
        return {}

def write_status(data_dir: str, status_data: Dict[str, Any]) -> None:
    """Write current status to status.json for PHP UI."""
    status_path = os.path.join(data_dir, 'status.json')
    temp_path = f"{status_path}.tmp"
    try:
        with open(temp_path, 'w') as f:
            json.dump(status_data, f, indent=2)
        os.replace(temp_path, status_path)
    except Exception as e:
        logging.getLogger('Daemon').error(f"Failed to write status file: {e}")

def write_pid(data_dir: str) -> None:
    """Write daemon PID to file."""
    pid_path = os.path.join(data_dir, 'daemon.pid')
    try:
        with open(pid_path, 'w') as f:
            f.write(str(os.getpid()))
    except Exception as e:
        logging.getLogger('Daemon').error(f"Failed to write PID file: {e}")

def remove_pid(data_dir: str) -> None:
    """Remove PID file."""
    pid_path = os.path.join(data_dir, 'daemon.pid')
    try:
        if os.path.exists(pid_path):
            os.remove(pid_path)
    except Exception as e:
        logging.getLogger('Daemon').error(f"Failed to remove PID file: {e}")

def main():
    global running, reload_requested
    
    # Register signals
    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGHUP, reload_handler)
    
    paths = get_loxberry_paths()
    
    # Initial config load
    config = load_config(paths['LBPCONFIGDIR'])
    
    # Setup logger
    lb_loglevel = config.get('loglevel', 6)
    logger = setup_logger(paths['LBPLOGDIR'], map_loxberry_loglevel(lb_loglevel))
    
    # Process Lock
    lock = acquire_lock(paths['LBPDATADIR'])
    logger.info("Starting UniFi Presence Daemon")
    
    write_pid(paths['LBPDATADIR'])
    
    # Extract config values
    tracked_devices_raw = config.get('tracked_devices', [])
    tracked_devices = [d for d in tracked_devices_raw if d.get('enabled', True)]
    poll_interval = config.get('poll_interval', 10)
    absence_timeout = config.get('absence_timeout', 120)
    
    # Initialize components
    unifi = UniFiAPI(
        host=config.get('unifi_host', '192.168.1.1'),
        port=config.get('unifi_port', 443),
        username=config.get('unifi_user', ''),
        password=config.get('unifi_password', ''),
        site=config.get('unifi_site', 'default'),
        verify_ssl=config.get('ssl_verify', False)
    )
    
    mqtt_enabled = config.get('mqtt_enabled', True)
    mqtt_pub = MQTTPublisher(prefix=config.get('mqtt_topic_prefix', 'unifi-presence'))
    mqtt_pub.configure(
        manual_host=config.get('mqtt_host', ''),
        manual_port=config.get('mqtt_port', 0),
        manual_user=config.get('mqtt_user', ''),
        manual_password=config.get('mqtt_password', '')
    )
    
    engine = PresenceEngine(absence_timeout=absence_timeout)
    
    # Connect MQTT
    if mqtt_enabled:
        mqtt_pub.connect()
    
    retry_delay = 5
    max_retry_delay = 60
    
    status = {
        "daemon_status": "starting",
        "last_poll": 0,
        "controller_connected": False,
        "mqtt_connected": mqtt_pub.connected,
        "devices": {}
    }
    
    ap_map = {}
    last_ap_map_refresh = 0

    # Main Loop
    while running:
        try:
            # Check for config changes on every cycle
            try:
                new_config = load_config(paths['LBPCONFIGDIR'])
                if new_config and 'tracked_devices' in new_config:
                    tracked_devices_raw = new_config.get('tracked_devices', [])
                    tracked_devices = [d for d in tracked_devices_raw if d.get('enabled', True)]
                    poll_interval = new_config.get('poll_interval', 10)
                    absence_timeout = new_config.get('absence_timeout', 120)
                    engine.set_timeout(absence_timeout)
                    mqtt_enabled = new_config.get('mqtt_enabled', True)
            except Exception as e:
                logger.debug(f"Config refresh error: {e}")

            if reload_requested:
                logger.info("Explicit configuration reload requested via SIGHUP...")
                lb_loglevel = config.get('loglevel', 6)
                logger.setLevel(map_loxberry_loglevel(lb_loglevel))
                reload_requested = False

            # Ensure MQTT connection
            if mqtt_enabled and not mqtt_pub.connected:
                logger.debug("Attempting MQTT reconnect...")
                mqtt_pub.connect()

            # 1. Ensure UniFi connection
            if not unifi.logged_in:
                logger.info("Attempting UniFi Controller login...")
                if unifi.login():
                    retry_delay = 5
                    status["controller_connected"] = True
                    # Force AP map refresh on login
                    last_ap_map_refresh = 0
                else:
                    status["controller_connected"] = False
                    raise UniFiAPIException("Login failed")
                    
            # 2. Refresh AP friendly name map periodically (every 60s)
            now_ts = time.time()
            if now_ts - last_ap_map_refresh > 60:
                try:
                    ap_map = unifi.get_ap_map()
                    last_ap_map_refresh = now_ts
                except Exception as e:
                    logger.debug(f"AP map refresh error: {e}")

            # 3. Poll Active Clients
            active_clients = unifi.get_active_clients(ap_map)
            status["last_poll"] = int(time.time())
            status["daemon_status"] = "running"
            
            # 4. Process Presence
            changes = engine.update(tracked_devices, active_clients)
            
            # 5. Publish MQTT updates
            if mqtt_enabled and mqtt_pub.connected:
                for change in changes:
                    alias = change['device_name']
                    is_present = change['new_state'] == 'present'
                    mqtt_pub.publish_presence(alias, is_present)
                    if is_present and 'details' in change:
                        mqtt_pub.publish_device_details(alias, change['details'])
                    
            # 6. Write Status File
            status["devices"] = engine.get_full_state()
            status["mqtt_connected"] = mqtt_pub.connected
            write_status(paths['LBPDATADIR'], status)
            
            # Sleep until next poll interval, checking shutdown flag frequently
            end_time = time.time() + poll_interval
            while running and time.time() < end_time and not reload_requested:
                time.sleep(0.5)
                
        except UniFiAPIException as e:
            logger.error(f"UniFi API Error: {e}")
            status["controller_connected"] = False
            unifi.logged_in = False
            unifi.cookie_jar.clear()  # Force re-login
            
            # Exponential backoff
            logger.info(f"Waiting {retry_delay}s before retry...")
            time.sleep(retry_delay)
            retry_delay = min(retry_delay * 2, max_retry_delay)
            
        except Exception as e:
            logger.error(f"Unexpected error in main loop: {e}", exc_info=True)
            time.sleep(5) # Prevent tight loop on crash
            
    # Shutdown sequence
    logger.info("Shutting down daemon gracefully...")
    status["daemon_status"] = "stopped"
    write_status(paths['LBPDATADIR'], status)
    
    try:
        unifi.logout()
    except:
        pass
        
    if mqtt_enabled:
        mqtt_pub.disconnect()
    remove_pid(paths['LBPDATADIR'])
    logger.info("Shutdown complete.")

if __name__ == '__main__':
    main()

