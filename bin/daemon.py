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

# A change of these settings needs a new connection
UNIFI_KEYS = ('unifi_host', 'unifi_port', 'unifi_user', 'unifi_password', 'unifi_site', 'ssl_verify')
MQTT_KEYS = ('mqtt_enabled', 'mqtt_topic_prefix', 'mqtt_retain', 'mqtt_host', 'mqtt_port', 'mqtt_user', 'mqtt_password')
MIN_POLL_INTERVAL = 5

def differs(old: Dict[str, Any], new: Dict[str, Any], keys) -> bool:
    return any(old.get(key) != new.get(key) for key in keys)

def number(value: Any, default: int, minimum: int) -> int:
    """Setting as number, never below the minimum (0 would query the controller without a pause)."""
    try:
        return max(int(value), minimum)
    except (TypeError, ValueError):
        return default

def create_unifi(config: Dict[str, Any]) -> UniFiAPI:
    return UniFiAPI(
        host=config.get('unifi_host', '192.168.1.1'),
        port=config.get('unifi_port', 443),
        username=config.get('unifi_user', ''),
        password=config.get('unifi_password', ''),
        site=config.get('unifi_site', 'default'),
        verify_ssl=config.get('ssl_verify', False)
    )

def create_mqtt(config: Dict[str, Any]) -> MQTTPublisher:
    mqtt_pub = MQTTPublisher(prefix=config.get('mqtt_topic_prefix') or 'unifi-presence',
                             retain=config.get('mqtt_retain', True))
    mqtt_pub.configure(
        manual_host=config.get('mqtt_host', ''),
        manual_port=config.get('mqtt_port', 0),
        manual_user=config.get('mqtt_user', ''),
        manual_password=config.get('mqtt_password', '')
    )
    return mqtt_pub

class StatePublisher:
    """Sends the states to MQTT and remembers what the broker already knows."""

    def __init__(self, mqtt_pub: MQTTPublisher):
        self.mqtt = mqtt_pub
        self.known = set()       # devices that have topics in the broker
        self.sent = {}           # topic -> last value, empty after a reconnect
        self.connection = 0

    def _send(self, key: str, value: Any, send) -> None:
        if self.sent.get(key) != value:
            send(value)
            self.sent[key] = value

    def publish(self, devices: Dict[str, Any], changes: list, controller: bool) -> None:
        if not self.mqtt.connected:
            return
        if self.connection != self.mqtt.connections:
            # Everything is sent again after a reconnect, a change must not get lost
            self.connection = self.mqtt.connections
            self.sent = {}
        self._send('controller', int(controller), lambda v: self.mqtt.publish_summary('controller', v))
        for alias in self.known - set(devices):
            self.mqtt.clear_device(alias)
            self.sent.pop('device/' + alias, None)
        self.known = set(devices)

        states = {alias: device['state'] for alias, device in devices.items()}
        for alias, state in states.items():
            if state != 'unknown':
                self._send('device/' + alias, state,
                           lambda v, a=alias: self.mqtt.publish_presence(a, v == 'present'))
        for change in changes:
            if change['new_state'] == 'present' and 'details' in change:
                self.mqtt.publish_device_details(change['device_name'], change['details'])

        # Values for the whole house, as soon as they are certain
        count = sum(state == 'present' for state in states.values())
        certain = bool(states) and 'unknown' not in states.values()
        if count or certain:
            self._send('anyone', int(count > 0), lambda v: self.mqtt.publish_summary('anyone', v))
        if certain:
            self._send('count', count, lambda v: self.mqtt.publish_summary('count', v))

    def publish_controller(self, connected: bool) -> None:
        if self.mqtt.connected:
            self._send('controller', int(connected), lambda v: self.mqtt.publish_summary('controller', v))

    def clear(self) -> None:
        """Remove all topics, e.g. because the prefix has changed."""
        if self.mqtt.connected:
            for alias in self.known:
                self.mqtt.clear_device(alias)
            self.mqtt.clear_summary()

def wait(seconds: float) -> None:
    """Sleep, but react to a shutdown or new settings immediately."""
    end_time = time.time() + seconds
    while running and not reload_requested and time.time() < end_time:
        time.sleep(0.5)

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
    poll_interval = number(config.get('poll_interval'), 10, MIN_POLL_INTERVAL)
    absence_timeout = number(config.get('absence_timeout'), 120, 0)
    
    # Initialize components
    unifi = create_unifi(config)
    mqtt_enabled = config.get('mqtt_enabled', True)
    mqtt_pub = create_mqtt(config)
    publisher = StatePublisher(mqtt_pub)
    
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
            reload_requested = False
            new_config = load_config(paths['LBPCONFIGDIR'])
            if new_config and new_config != config:
                logger.info("Settings have changed")
                tracked_devices = [d for d in new_config.get('tracked_devices', []) if d.get('enabled', True)]
                poll_interval = number(new_config.get('poll_interval'), 10, MIN_POLL_INTERVAL)
                absence_timeout = number(new_config.get('absence_timeout'), 120, 0)
                engine.set_timeout(absence_timeout)
                logger.setLevel(map_loxberry_loglevel(new_config.get('loglevel', 6)))
                
                if differs(config, new_config, UNIFI_KEYS):
                    unifi.logout()
                    unifi = create_unifi(new_config)
                    retry_delay = 5
                if differs(config, new_config, MQTT_KEYS):
                    if config.get('mqtt_topic_prefix') != new_config.get('mqtt_topic_prefix'):
                        publisher.clear()
                    mqtt_pub.disconnect()
                    mqtt_enabled = new_config.get('mqtt_enabled', True)
                    mqtt_pub = create_mqtt(new_config)
                    publisher = StatePublisher(mqtt_pub)
                config = new_config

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
            status["controller_connected"] = True
            if mqtt_enabled:
                publisher.publish(engine.get_full_state(), changes, True)
                    
            # 6. Write Status File
            status["devices"] = engine.get_full_state()
            status["mqtt_connected"] = mqtt_pub.connected
            write_status(paths['LBPDATADIR'], status)
            
            wait(poll_interval)
                
        except UniFiAPIException as e:
            logger.error(f"UniFi API Error: {e}")
            status["controller_connected"] = False
            engine.interrupt()
            unifi.logged_in = False
            unifi.cookie_jar.clear()  # Force re-login
            if mqtt_enabled:
                publisher.publish_controller(False)
            status["mqtt_connected"] = mqtt_pub.connected
            write_status(paths['LBPDATADIR'], status)
            
            # Exponential backoff
            logger.info(f"Waiting {retry_delay}s before retry...")
            wait(retry_delay)
            retry_delay = min(retry_delay * 2, max_retry_delay)
            
        except Exception as e:
            logger.error(f"Unexpected error in main loop: {e}", exc_info=True)
            wait(5) # Prevent tight loop on crash
            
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

