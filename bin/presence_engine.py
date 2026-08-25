#!/usr/bin/env python3
import time
import logging
import threading
from typing import List, Dict, Any

class PresenceEngine:
    """State engine for tracking device presence with debounce logic."""
    
    def __init__(self, absence_timeout: int = 300):
        self.absence_timeout = absence_timeout
        self.logger = logging.getLogger('PresenceEngine')
        
        # Thread safety lock
        self.lock = threading.Lock()
        
        # State tracking: normalized_mac -> state_dict
        self.states: Dict[str, Dict[str, Any]] = {}

    @staticmethod
    def _norm_mac(mac: str) -> str:
        """Normalize MAC address for reliable matching (lowercase, colon-separated)."""
        if not mac:
            return ""
        return mac.replace('-', ':').replace('.', ':').strip().lower()

    def set_timeout(self, timeout: int) -> None:
        """Update the absence timeout dynamically."""
        with self.lock:
            self.absence_timeout = timeout
            
    def update(self, tracked_devices: List[Dict[str, Any]], active_clients: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Update state based on current active clients and tracked devices configuration.
        Returns a list of state changes.
        """
        changes = []
        now = int(time.time())
        
        # Create quick lookup for active clients by normalized MAC
        active_map = {self._norm_mac(c.get('mac', '')): c for c in active_clients if c.get('mac')}
        
        current_tracked_macs = set()
        
        with self.lock:
            for device in tracked_devices:
                if not device.get('enabled', True):
                    continue
                
                alias = device.get('alias', 'unknown')
                raw_mac = device.get('mac', '')
                mac = self._norm_mac(raw_mac)
                
                if not mac:
                    continue
                
                current_tracked_macs.add(mac)
                
                # Initialize state if not present
                if mac not in self.states:
                    self.states[mac] = {
                        'alias': alias,
                        'mac': raw_mac or mac,
                        'current_state': 'absent',
                        'last_seen_time': 0,
                        'state_changed_at': now,
                        'last_details': {}
                    }
                
                state = self.states[mac]
                state['alias'] = alias
                state['mac'] = raw_mac or mac
                
                is_currently_active = mac in active_map
                
                if is_currently_active:
                    client_info = active_map[mac]
                    
                    # Update last seen and details
                    state['last_seen_time'] = client_info.get('last_seen_epoch') or now
                    state['last_details'] = {
                        'ip': client_info.get('ip', ''),
                        'rssi': client_info.get('rssi', 0),
                        'ssid': client_info.get('essid', ''),
                        'ap': client_info.get('ap') or client_info.get('ap_name') or client_info.get('ap_mac', ''),
                        'ap_mac': client_info.get('ap_mac', ''),
                        'last_seen': client_info.get('last_seen', ''),
                        'last_seen_epoch': client_info.get('last_seen_epoch', now),
                        'uptime': client_info.get('uptime', 0),
                        'uptime_formatted': client_info.get('uptime_formatted', '-'),
                        'vendor': client_info.get('vendor', ''),
                        'network': client_info.get('network', ''),
                        'experience': client_info.get('experience', ''),
                        'technology': client_info.get('technology', ''),
                        'channel': client_info.get('channel', ''),
                        'tx_rate_mbps': client_info.get('tx_rate_mbps', 0),
                        'rx_rate_mbps': client_info.get('rx_rate_mbps', 0)
                    }
                    
                    # Transition: ABSENT -> PRESENT (immediate)
                    if state['current_state'] == 'absent':
                        state['current_state'] = 'present'
                        state['state_changed_at'] = now
                        self.logger.info(f"Device {alias} ({mac}) is now PRESENT")
                        changes.append({
                            'device_name': alias,
                            'mac': mac,
                            'new_state': 'present',
                            'details': state['last_details']
                        })
                else:
                    # Device not in active clients list
                    # Transition: PRESENT -> ABSENT (delayed)
                    if state['current_state'] == 'present':
                        time_since_last_seen = now - state['last_seen_time']
                        
                        if time_since_last_seen >= self.absence_timeout:
                            state['current_state'] = 'absent'
                            state['state_changed_at'] = now
                            self.logger.info(f"Device {alias} ({mac}) is now ABSENT (timeout: {time_since_last_seen}s)")
                            changes.append({
                                'device_name': alias,
                                'mac': mac,
                                'new_state': 'absent',
                                'details': state['last_details']
                            })

            # Clean up devices no longer in tracked list
            for mac in list(self.states.keys()):
                if mac not in current_tracked_macs:
                    del self.states[mac]
                            
        return changes

    def get_full_state(self) -> Dict[str, Any]:
        """Return the complete current state for status reporting."""
        with self.lock:
            result = {}
            for mac, state in self.states.items():
                alias = state['alias']
                result[alias] = {
                    'mac': state['mac'],
                    'state': state['current_state'],
                    'last_seen': state['last_seen_time'],
                    'state_since': state['state_changed_at']
                }
                # Merge in details
                result[alias].update(state['last_details'])
            return result
