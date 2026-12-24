#!/usr/bin/env python3
import json
import logging
import os
import time
import paho.mqtt.client as mqtt
from typing import Dict, Any, Optional

class MQTTPublisher:
    """MQTT publishing module for LoxBerry."""
    
    def __init__(self, prefix: str, retain: bool = True):
        self.prefix = prefix
        self.retain = retain
        self.logger = logging.getLogger('MQTTPublisher')
        
        # Unique client id per process
        client_id = f"unifi_presence_{os.getpid()}"
        self.client = mqtt.Client(client_id=client_id)
        
        # Callbacks
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        
        self.connected = False
        self.connections = 0     # number of connects, to notice a reconnect
        self._loop_started = False
        
        # Configuration
        self.host = "localhost"
        self.port = 1883
        self.user = ""
        self.password = ""
        
    def configure(self, manual_host: str = "", manual_port: int = 0, manual_user: str = "", manual_password: str = "") -> None:
        """Configure MQTT credentials, falling back to LoxBerry defaults if needed."""
        # 1. Try manual config from plugin.json
        if manual_host:
            self.host = manual_host
            self.port = manual_port if manual_port > 0 else 1883
            self.user = manual_user
            self.password = manual_password
            self.logger.debug("Using manual MQTT configuration from plugin settings.")
        else:
            # 2. Try reading from LoxBerry MQTT gateway credentials in general.json
            lbhome = os.environ.get('LBHOMEDIR', '')
            if not lbhome:
                # Derive LBHOMEDIR
                script_dir = os.path.dirname(os.path.abspath(__file__))
                lbhome = os.path.dirname(os.path.dirname(os.path.dirname(script_dir)))

            if lbhome:
                # Check general.json
                general_path = os.path.join(lbhome, "config", "system", "general.json")
                if os.path.exists(general_path):
                    try:
                        with open(general_path, "r") as f:
                            gen = json.load(f)
                            mqtt_cfg = gen.get("Mqtt") or gen.get("MQTT") or {}
                            if mqtt_cfg:
                                # Check standard LoxBerry keys: Brokeruser, Brokerpass, Brokerhost, Brokerport
                                self.user = mqtt_cfg.get("Brokeruser") or mqtt_cfg.get("Username") or mqtt_cfg.get("User") or ""
                                self.password = mqtt_cfg.get("Brokerpass") or mqtt_cfg.get("Password") or mqtt_cfg.get("Pass") or ""
                                self.host = mqtt_cfg.get("Brokerhost") or mqtt_cfg.get("Host") or "localhost"
                                port_val = mqtt_cfg.get("Brokerport") or mqtt_cfg.get("Port") or 1883
                                try:
                                    self.port = int(port_val)
                                except (ValueError, TypeError):
                                    self.port = 1883
                                self.logger.info(f"Loaded LoxBerry MQTT Gateway config from general.json (Host: {self.host}:{self.port}, User: {self.user})")
                    except Exception as e:
                        self.logger.warning(f"Could not parse general.json: {e}")

                # Check mqttgateway plugin config as fallback
                if not self.user:
                    mqttgw_path = os.path.join(lbhome, "config", "plugins", "mqttgateway", "mqtt.json")
                    if os.path.exists(mqttgw_path):
                        try:
                            with open(mqttgw_path, "r") as f:
                                mgw = json.load(f)
                                self.user = mgw.get("brokeruser") or mgw.get("user") or ""
                                self.password = mgw.get("brokerpass") or mgw.get("pass") or ""
                                self.host = mgw.get("brokerhost") or self.host
                                self.logger.info("Loaded credentials from mqttgateway/mqtt.json")
                        except Exception as e:
                            self.logger.debug(f"Could not parse mqttgateway config: {e}")

        # Set username/password if available
        if self.user:
            self.client.username_pw_set(self.user, self.password)

    def connect(self) -> bool:
        """Connect to the MQTT broker. After the first call paho-mqtt connects again by itself.

        Never call reconnect() here: it takes away the socket that the thread of paho-mqtt is just
        using. The thread can end with an error then, and there is no connection until a restart.
        """
        if self._loop_started:
            return self.connected

        self.logger.info(f"Connecting to MQTT Broker at {self.host}:{self.port}...")

        # Set Last Will and Testament
        lwt_topic = f"{self.prefix}/status"
        self.client.will_set(lwt_topic, "offline", qos=1, retain=True)

        try:
            self.client.reconnect_delay_set(1, 10)
            self.client.connect_async(self.host, self.port, 60)
            self.client.loop_start()
            self._loop_started = True
        except Exception as e:
            self.logger.error(f"Failed to connect to MQTT broker: {e}")
            return False

        # The answer of the broker comes in the other thread. Without waiting the first values are not sent
        end_time = time.time() + 2
        while not self.connected and time.time() < end_time:
            time.sleep(0.05)
        if not self.connected:
            self.logger.error("No connection to the MQTT broker yet, trying again in the background")
        return self.connected

    def disconnect(self) -> None:
        """Disconnect cleanly from the MQTT broker."""
        if self._loop_started:
            self.logger.info("Disconnecting from MQTT broker...")
            # Publish offline before clean disconnect
            info = self.publish_status("offline")
            try:
                # Without waiting the message is lost, and a clean disconnect does not trigger the last will
                # (wait_for_publish() has no timeout in the paho-mqtt of Debian 11)
                end_time = time.time() + 2
                while info and self.connected and not info.is_published() and time.time() < end_time:
                    time.sleep(0.05)
            except (ValueError, RuntimeError) as e:
                self.logger.debug(f"Could not wait for the last message: {e}")
            self.client.disconnect()
            self.client.loop_stop()
            self._loop_started = False
            self.connected = False

    def _on_connect(self, client: mqtt.Client, userdata: Any, flags: Dict, rc: int) -> None:
        """Callback when connected to broker."""
        if rc == 0:
            self.connected = True
            self.connections += 1
            self.logger.info("Successfully connected to MQTT broker")
            self.publish_status("online")
        else:
            self.logger.error(f"MQTT connection failed with result code {rc}")

    def _on_disconnect(self, client: mqtt.Client, userdata: Any, rc: int) -> None:
        """Callback when disconnected from broker."""
        self.connected = False
        if rc != 0:
            self.logger.warning(f"Unexpected MQTT disconnection (code {rc}), will auto-reconnect")

    def publish_status(self, status: str) -> Any:
        """Publish daemon status ('online' or 'offline')."""
        topic = f"{self.prefix}/status"
        return self._publish(topic, status, retain=True)

    def publish_summary(self, name: str, value: Any) -> None:
        """Publish a value for the whole house, e.g. 'anyone', 'count' or 'controller'."""
        self._publish(f"{self.prefix}/{name}", str(value), retain=self.retain)

    def clear_summary(self) -> None:
        """Remove the values for the whole house from the broker."""
        for name in ("anyone", "count", "controller"):
            self._publish(f"{self.prefix}/{name}", "", retain=True)

    def publish_presence(self, device_name: str, is_present: bool) -> None:
        """Publish presence state for a device (1=present, 0=absent)."""
        topic = f"{self.prefix}/{device_name}/presence"
        val = "1" if is_present else "0"
        self._publish(topic, val, retain=self.retain)

    def publish_device_details(self, device_name: str, details: Dict[str, Any]) -> None:
        """Publish individual detail topics and a combined JSON topic."""
        base_topic = f"{self.prefix}/{device_name}"
        
        # Publish all individual topics
        for key, val in details.items():
            if val is not None:
                self._publish(f"{base_topic}/{key}", str(val), retain=self.retain)
                
        # Publish JSON topic with UTF-8 support
        json_payload = json.dumps(details, ensure_ascii=False)
        self._publish(f"{base_topic}/json", json_payload, retain=self.retain)

    def clear_device(self, device_name: str) -> None:
        """Clear all retained messages for a device by sending empty payloads."""
        base_topic = f"{self.prefix}/{device_name}"
        topics = [
            f"{base_topic}/presence",
            f"{base_topic}/mac",
            f"{base_topic}/ip",
            f"{base_topic}/rssi",
            f"{base_topic}/ssid",
            f"{base_topic}/ap",
            f"{base_topic}/ap_mac",
            f"{base_topic}/last_seen",
            f"{base_topic}/last_seen_epoch",
            f"{base_topic}/uptime",
            f"{base_topic}/uptime_formatted",
            f"{base_topic}/vendor",
            f"{base_topic}/network",
            f"{base_topic}/technology",
            f"{base_topic}/channel",
            f"{base_topic}/experience",
            f"{base_topic}/tx_rate_mbps",
            f"{base_topic}/rx_rate_mbps",
            f"{base_topic}/json"
        ]
        
        for topic in topics:
            self._publish(topic, "", retain=True)
            
    def _publish(self, topic: str, payload: str, retain: bool = False, qos: int = 1) -> Any:
        """Internal helper to publish a message."""
        if not self.connected:
            self.logger.debug(f"Not connected to MQTT, buffering/dropping message for {topic}")
            # The Paho client will buffer QoS > 0 messages if configured, 
            # but we just rely on standard Paho behavior here.
            
        try:
            info = self.client.publish(topic, payload, qos=qos, retain=retain)
            self.logger.debug(f"Published to {topic}: {payload}")
            return info
        except Exception as e:
            self.logger.error(f"Failed to publish to {topic}: {e}")
