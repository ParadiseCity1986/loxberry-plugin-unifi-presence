#!/usr/bin/env python3
import time
import logging
import threading
from typing import List, Dict, Any

class PresenceEngine:
    """
    State engine for tracking device presence with debounce logic.
    Supports multiple MAC addresses per alias (e.g. 2.4GHz + 5GHz multi-SSID or randomized MACs).
    An alias is considered PRESENT if ANY of its assigned MACs is present.
    """
    
    def __init__(self, absence_timeout: int = 120):
        self.absence_timeout = absence_timeout
        self.logger = logging.getLogger('PresenceEngine')
        
        # Thread safety lock
        self.lock = threading.Lock()
        
        # True if the controller was not reachable since the last update
        self.interrupted = False

        # State tracking: normalized_mac -> state_dict
        self.mac_states: Dict[str, Dict[str, Any]] = {}
        # Alias aggregate states: alias -> aggregate_dict
        self.alias_states: Dict[str, Dict[str, Any]] = {}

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
            
    def interrupt(self) -> None:
        """The controller could not be asked, so nobody knows who has left in the meantime."""
        self.interrupted = True

    def update(self, tracked_devices: List[Dict[str, Any]], active_clients: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Update state based on current active clients and tracked devices configuration.
        Aggregates multiple MACs sharing the same alias.
        Returns a list of state changes per alias.
        """
        changes = []
        now = int(time.time())
        
        # Nobody was watching for a while: every device gets the full timeout again
        outage = self.interrupted
        self.interrupted = False
        
        # Create quick lookup for active clients by normalized MAC
        active_map = {self._norm_mac(c.get('mac', '')): c for c in active_clients if c.get('mac')}
        
        # Group tracked devices by alias
        alias_to_macs: Dict[str, List[Dict[str, Any]]] = {}
        current_tracked_macs = set()
        
        with self.lock:
            for device in tracked_devices:
                if not device.get('enabled', True):
                    continue
                
                alias = device.get('alias', '').strip() or 'unknown'
                raw_mac = device.get('mac', '')
                mac = self._norm_mac(raw_mac)
                
                if not mac:
                    continue
                
                current_tracked_macs.add(mac)
                if alias not in alias_to_macs:
                    alias_to_macs[alias] = []
                alias_to_macs[alias].append({'mac': mac, 'raw_mac': raw_mac, 'device': device})
                
                # 1. Update individual MAC state
                if mac not in self.mac_states:
                    self.mac_states[mac] = {
                        'alias': alias,
                        'mac': raw_mac or mac,
                        # Not absent yet: after a restart the phone may just be sleeping
                        'current_state': 'unknown',
                        'last_seen_time': 0,
                        'waiting_since': now,
                        'state_changed_at': now,
                        'last_details': {}
                    }
                
                mac_state = self.mac_states[mac]
                mac_state['alias'] = alias
                mac_state['mac'] = raw_mac or mac
                
                is_currently_active = mac in active_map
                
                if is_currently_active:
                    client_info = active_map[mac]
                    mac_state['last_seen_time'] = min(client_info.get('last_seen_epoch') or now, now)
                    mac_state['waiting_since'] = mac_state['last_seen_time']
                    mac_state['current_state'] = 'present'
                    mac_state['last_details'] = {
                        'mac': raw_mac or mac,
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
                else:
                    # Debounce check for this MAC
                    if mac_state['current_state'] != 'absent':
                        if outage:
                            mac_state['waiting_since'] = now
                        if now - mac_state['waiting_since'] >= self.absence_timeout:
                            mac_state['current_state'] = 'absent'

            # 2. Clean up removed MACs
            for mac in list(self.mac_states.keys()):
                if mac not in current_tracked_macs:
                    del self.mac_states[mac]

            # 3. Compute aggregate state per alias
            for alias, mac_list in alias_to_macs.items():
                active_mac_states = [self.mac_states[item['mac']] for item in mac_list if item['mac'] in self.mac_states and self.mac_states[item['mac']]['current_state'] == 'present']
                all_mac_states = [self.mac_states[item['mac']] for item in mac_list if item['mac'] in self.mac_states]
                
                alias_is_present = len(active_mac_states) > 0
                if alias_is_present:
                    new_state = 'present'
                elif all(s['current_state'] == 'absent' for s in all_mac_states):
                    new_state = 'absent'
                else:
                    # Not decided yet, keep the last known state
                    new_state = self.alias_states.get(alias, {}).get('current_state', 'unknown')
                
                # Choose best details for this alias
                best_details = {}
                if alias_is_present:
                    # Prioritize: 1. Currently live in active_map, 2. Latest seen time, 3. Best RSSI
                    active_mac_states.sort(
                        key=lambda s: (
                            self._norm_mac(s.get('mac', '')) in active_map,
                            s.get('last_seen_time', 0),
                            s.get('last_details', {}).get('rssi', -999)
                        ),
                        reverse=True
                    )
                    best_mac_state = active_mac_states[0]
                    best_details = dict(best_mac_state.get('last_details', {}))
                else:
                    # All absent - pick the one seen most recently
                    if all_mac_states:
                        all_mac_states.sort(key=lambda s: s.get('last_seen_time', 0), reverse=True)
                        best_mac_state = all_mac_states[0]
                        best_details = dict(best_mac_state.get('last_details', {}))
                
                # Check previous alias state
                if alias not in self.alias_states:
                    self.alias_states[alias] = {
                        'alias': alias,
                        'current_state': 'unknown',
                        'state_changed_at': now,
                        'details': best_details
                    }
                
                alias_state_obj = self.alias_states[alias]
                old_state = alias_state_obj['current_state']
                
                # Always keep latest details updated
                alias_state_obj['details'] = best_details
                
                # Did state transition?
                if new_state != old_state:
                    alias_state_obj['current_state'] = new_state
                    alias_state_obj['state_changed_at'] = now
                    
                    self.logger.info(f"Device alias '{alias}' is now {new_state.upper()} (matching {len(mac_list)} MACs)")
                    changes.append({
                        'device_name': alias,
                        'new_state': new_state,
                        'details': best_details
                    })
                elif new_state == 'present':
                    # If still present, optionally refresh details in changes
                    changes.append({
                        'device_name': alias,
                        'new_state': 'present',
                        'details': best_details
                    })

            # Clean up removed aliases
            for alias in list(self.alias_states.keys()):
                if alias not in alias_to_macs:
                    del self.alias_states[alias]
                            
        return changes

    def get_full_state(self) -> Dict[str, Any]:
        """Return the complete current aggregate state per alias for status reporting."""
        with self.lock:
            result = {}
            for alias, state_obj in self.alias_states.items():
                details = state_obj.get('details', {})
                result[alias] = {
                    'alias': alias,
                    'mac': details.get('mac', '-'),
                    'state': state_obj['current_state'],
                    'last_seen': details.get('last_seen', ''),
                    'last_seen_epoch': details.get('last_seen_epoch', 0),
                    'state_since': state_obj['state_changed_at'],
                    'ip': details.get('ip', '-'),
                    'rssi': details.get('rssi', 0),
                    'ssid': details.get('ssid', '-'),
                    'ap': details.get('ap', '-'),
                    'ap_mac': details.get('ap_mac', '-'),
                    'uptime': details.get('uptime', 0),
                    'uptime_formatted': details.get('uptime_formatted', '-'),
                    'vendor': details.get('vendor', '-'),
                    'network': details.get('network', '-'),
                    'experience': details.get('experience', '-'),
                    'technology': details.get('technology', '-'),
                    'channel': details.get('channel', '-'),
                    'tx_rate_mbps': details.get('tx_rate_mbps', 0),
                    'rx_rate_mbps': details.get('rx_rate_mbps', 0)
                }
            return result
