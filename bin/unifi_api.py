#!/usr/bin/env python3
"""UniFi Controller REST API Client - uses only Python standard library (no 'requests' needed)."""
import json
import logging
import ssl
import os
import sys
import time
import http.cookiejar
import urllib.request
import urllib.error
import urllib.parse
from typing import Dict, List, Any, Optional


def format_uptime(seconds: Any) -> str:
    """Format seconds into readable Xh Ym Zs format."""
    if not seconds:
        return "-"
    try:
        sec = int(seconds)
        days, rem = divmod(sec, 86400)
        hours, rem = divmod(rem, 3600)
        minutes, s = divmod(rem, 60)
        if days > 0:
            return f"{days}d {hours}h {minutes}m {s}s"
        elif hours > 0:
            return f"{hours}h {minutes}m {s}s"
        elif minutes > 0:
            return f"{minutes}m {s}s"
        else:
            return f"{s}s"
    except Exception:
        return str(seconds)


def format_datetime(timestamp: Any) -> str:
    """Format Unix timestamp into YYYY-MM-DD HH:MM:SS."""
    if not timestamp:
        return "-"
    try:
        return time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(int(timestamp)))
    except Exception:
        return str(timestamp)


def format_wifi_proto(proto: str) -> str:
    """Format WiFi protocol into friendly string."""
    mapping = {
        'a': 'WiFi 1 (802.11a)',
        'b': 'WiFi 2 (802.11b)',
        'g': 'WiFi 3 (802.11g)',
        'n': 'WiFi 4 (802.11n)',
        'ac': 'WiFi 5 (802.11ac)',
        'ax': 'WiFi 6 (802.11ax)',
        'be': 'WiFi 7 (802.11be)'
    }
    return mapping.get((proto or '').lower(), proto or '-')


class UniFiAPIException(Exception):
    """Custom exception for UniFi API errors."""
    pass


class UniFiAPI:
    """Client for the UniFi Controller REST API using urllib (stdlib)."""

    def __init__(self, host: str, port: int, username: str, password: str,
                 site: str = 'default', verify_ssl: bool = False):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.site = site
        self.verify_ssl = verify_ssl

        self.logger = logging.getLogger('UniFiAPI')

        # Flags for controller type
        self.is_unifi_os = False
        self.api_prefix = ""
        self.base_url = f"https://{self.host}:{self.port}"
        self.csrf_token = None
        self.logged_in = False

        # Setup cookie-based session via urllib
        self.cookie_jar = http.cookiejar.CookieJar()
        # SSL context
        self.ssl_ctx = ssl.create_default_context()
        if not self.verify_ssl:
            self.ssl_ctx.check_hostname = False
            self.ssl_ctx.verify_mode = ssl.CERT_NONE

        self.opener = urllib.request.build_opener(
            urllib.request.HTTPSHandler(context=self.ssl_ctx),
            urllib.request.HTTPCookieProcessor(self.cookie_jar)
        )

    def _request(self, method: str, url: str, data: Optional[dict] = None,
                 timeout: int = 10) -> dict:
        """Make an HTTP request and return parsed JSON."""
        headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json, text/plain, */*'
        }
        if self.csrf_token:
            headers['X-CSRF-Token'] = self.csrf_token

        body = json.dumps(data).encode('utf-8') if data is not None else None
        req = urllib.request.Request(url, data=body, headers=headers, method=method)

        try:
            with self.opener.open(req, timeout=timeout) as resp:
                # Capture CSRF token from response headers if present
                for name, val in resp.headers.items():
                    if name.lower() in ('x-csrf-token', 'csrf-token'):
                        self.csrf_token = val

                raw = resp.read().decode('utf-8', errors='ignore')
                if not raw or not raw.strip():
                    return {}
                try:
                    return json.loads(raw)
                except Exception:
                    return {"raw": raw}
        except urllib.error.HTTPError as e:
            err_body = ""
            try:
                err_body = e.read().decode('utf-8', errors='ignore')
            except Exception:
                pass
            raise UniFiAPIException(f"HTTP {e.code}: {e.reason} {err_body}".strip())
        except urllib.error.URLError as e:
            raise UniFiAPIException(f"Connection failed: {e.reason}")
        except Exception as e:
            raise UniFiAPIException(f"Request failed: {str(e)}")

    def login(self) -> bool:
        """Authenticate with the UniFi controller."""
        self.cookie_jar.clear()
        self.logged_in = False

        err_os = ""
        err_classic = ""

        # Strategy 1: UniFi OS (UDM, Cloud Key Gen2, etc.)
        try:
            url = f"{self.base_url}/api/auth/login"
            payload = {'username': self.username, 'password': self.password, 'rememberMe': True}
            self._request("POST", url, payload)
            self.is_unifi_os = True
            self.api_prefix = "/proxy/network"
            self.logged_in = True
            self.logger.info("Logged in to UniFi OS Controller")
            return True
        except UniFiAPIException as e:
            err_os = str(e)

        # Strategy 2: Classic Controller (port 8443 or software controller)
        try:
            url = f"{self.base_url}/api/login"
            payload = {'username': self.username, 'password': self.password, 'remember': True}
            self._request("POST", url, payload)
            self.is_unifi_os = False
            self.api_prefix = ""
            self.logged_in = True
            self.logger.info("Logged in to Classic UniFi Controller")
            return True
        except UniFiAPIException as e:
            err_classic = str(e)

        self.logger.error(f"Login failed: UniFi OS ({err_os}) | Classic ({err_classic})")
        raise UniFiAPIException(f"Authentication failed. Details: UniFi OS ({err_os}) | Classic ({err_classic})")

    def logout(self) -> None:
        """Log out from the controller."""
        if not self.logged_in:
            return
        try:
            if self.is_unifi_os:
                self._request("POST", f"{self.base_url}/api/auth/logout")
            else:
                self._request("POST", f"{self.base_url}/api/logout")
        except Exception:
            pass
        finally:
            self.logged_in = False
            self.cookie_jar.clear()

    def _api_get(self, endpoint: str) -> dict:
        """Helper to make a GET request to a network API endpoint with auto-relogin."""
        url = f"{self.base_url}{self.api_prefix}{endpoint}"
        try:
            return self._request("GET", url)
        except UniFiAPIException as e:
            if "401" in str(e) or "403" in str(e):
                self.logger.info("Session expired, re-authenticating...")
                self.login()
                return self._request("GET", url)
            raise

    def get_ap_map(self) -> Dict[str, str]:
        """Fetch UniFi devices and map device MAC to its friendly name."""
        try:
            endpoint = f"/api/s/{self.site}/stat/device"
            data = self._api_get(endpoint)
            ap_map = {}
            for dev in data.get("data", []):
                mac = dev.get("mac", "").lower()
                name = dev.get("name") or dev.get("model") or dev.get("hostname") or mac
                if mac:
                    ap_map[mac] = name
            return ap_map
        except Exception as e:
            self.logger.debug(f"Could not load AP map: {e}")
            return {}

    def get_active_clients(self, ap_map: Optional[Dict[str, str]] = None) -> List[Dict[str, Any]]:
        """Get currently connected clients with rich details, resolving AP MAC to friendly name."""
        endpoint = f"/api/s/{self.site}/stat/sta"
        data = self._api_get(endpoint)

        clients = []
        for client in data.get("data", []):
            is_wired = client.get("is_wired", False)
            raw_ap_mac = client.get("ap_mac", "")
            essid = client.get("essid", "")

            # If wireless client is disconnected (no AP and no SSID), skip it
            if not is_wired and not raw_ap_mac and not essid:
                continue

            ap_display = raw_ap_mac
            if ap_map and raw_ap_mac:
                ap_display = ap_map.get(raw_ap_mac.lower(), raw_ap_mac)

            uptime_sec = client.get("uptime", 0)
            raw_last_seen = client.get("last_seen", int(time.time()))
            
            # WiFi / Radio details
            radio_proto = client.get("radio_proto", "")
            channel = client.get("channel", "")
            radio = client.get("radio", "")
            radio_desc = f"{channel} ({radio})" if channel and radio else str(channel or radio or '-')

            # Satisfaction / Experience
            satisfaction = client.get("satisfaction") or client.get("wifi_experience_score")
            satisfaction_str = f"{satisfaction}%" if satisfaction is not None else "-"

            # Vendor / OUI
            vendor = client.get("oui") or client.get("fingerprint_override") or client.get("vendor", "")

            clients.append({
                "mac": client.get("mac", ""),
                "ip": client.get("ip", ""),
                "hostname": client.get("hostname", ""),
                "name": client.get("name", ""),
                "essid": client.get("essid", ""),
                "ap_mac": raw_ap_mac,
                "ap": ap_display,
                "rssi": client.get("rssi", 0),
                "last_seen": format_datetime(raw_last_seen),
                "last_seen_epoch": int(raw_last_seen),
                "uptime": int(uptime_sec),
                "uptime_formatted": format_uptime(uptime_sec),
                "vendor": vendor,
                "network": client.get("network", ""),
                "experience": satisfaction_str,
                "technology": format_wifi_proto(radio_proto),
                "channel": radio_desc,
                "tx_rate_mbps": round(client.get("tx_rate", 0) / 1000, 1) if client.get("tx_rate") else 0,
                "rx_rate_mbps": round(client.get("rx_rate", 0) / 1000, 1) if client.get("rx_rate") else 0,
                "is_wired": client.get("is_wired", False)
            })
        return clients

    def get_all_known_clients(self) -> List[Dict[str, Any]]:
        """Get all historically known clients for discovery."""
        endpoint = f"/api/s/{self.site}/rest/user"
        data = self._api_get(endpoint)
        return data.get("data", [])

    def get_sysinfo(self) -> Dict[str, Any]:
        """Get controller system info."""
        endpoint = f"/api/s/{self.site}/stat/sysinfo"
        data = self._api_get(endpoint)
        if data.get("data") and len(data["data"]) > 0:
            return data["data"][0]
        return {}

    def test_connection(self) -> Dict[str, Any]:
        """Test connectivity and return controller version."""
        if not self.logged_in:
            self.login()
        sysinfo = self.get_sysinfo()
        return {
            "success": True,
            "version": sysinfo.get("version", "unknown"),
            "is_unifi_os": self.is_unifi_os
        }


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description="UniFi Controller API Client")
    parser.add_argument('--test', action='store_true', help='Test connection')
    parser.add_argument('--discover', action='store_true', help='Discover clients')
    parser.add_argument('--host', type=str, help='Controller host/IP')
    parser.add_argument('--port', type=int, default=443, help='Controller port')
    parser.add_argument('--user', type=str, help='Username')
    parser.add_argument('--pass', dest='password', type=str, help='Password')
    parser.add_argument('--site', type=str, default='default', help='Site name')
    parser.add_argument('--type', type=str, help='Controller type')

    args = parser.parse_args()

    if not args.test and not args.discover:
        sys.exit(0)

    try:
        host = args.host
        port = args.port
        user = args.user
        password = args.password
        site = args.site

        # If any parameter is missing, attempt to read from plugin.json
        if not host or not user or not password:
            config_dir = os.environ.get('LBPCONFIGDIR', '')
            if not config_dir:
                script_dir = os.path.dirname(os.path.abspath(__file__))
                plugin_name = os.path.basename(script_dir)
                lbhome = os.path.dirname(os.path.dirname(os.path.dirname(script_dir)))
                config_dir = os.path.join(lbhome, 'config', 'plugins', plugin_name)
            config_path = os.path.join(config_dir, 'plugin.json')
            if os.path.exists(config_path):
                try:
                    with open(config_path, 'r') as f:
                        config = json.load(f)
                        if not host:
                            host = config.get('unifi_host', '')
                        if not port:
                            port = config.get('unifi_port', 443)
                        if not user:
                            user = config.get('unifi_user', '')
                        if not password:
                            password = config.get('unifi_password', '')
                        if not site or site == 'default':
                            site = config.get('unifi_site', 'default')
                except Exception:
                    pass

        if not host or not user:
            print(json.dumps({"success": False,
                              "message": "Missing connection parameters (Host or Username empty)"}))
            sys.exit(1)

        # Suppress logging to stdout so JSON output is clean
        logging.getLogger().setLevel(logging.CRITICAL)

        api = UniFiAPI(host, port, user, password, site, verify_ssl=False)

        if args.test:
            result = api.test_connection()
            print(json.dumps(result))
            sys.exit(0)

        if args.discover:
            api.login()
            active_clients = api.get_active_clients()
            active_map = {c.get('mac', '').lower(): c for c in active_clients if c.get('mac')}
            
            clients_raw = api.get_all_known_clients()
            clients = []
            seen_macs = set()
            
            for client in clients_raw:
                raw_mac = client.get('mac', '')
                if not raw_mac:
                    continue
                mac_lower = raw_mac.lower()
                seen_macs.add(mac_lower)
                
                is_online = mac_lower in active_map
                act = active_map.get(mac_lower, {})
                
                name = client.get('name') or client.get('hostname') or act.get('name') or act.get('hostname') or ''
                hostname = client.get('hostname') or act.get('hostname') or ''
                ip = act.get('ip') or client.get('last_ip') or client.get('ip', '')
                is_wired = client.get('is_wired', False) or act.get('is_wired', False)
                
                clients.append({
                    'mac': raw_mac,
                    'name': name,
                    'hostname': hostname,
                    'ip': ip,
                    'type': 'LAN' if is_wired else 'WiFi',
                    'is_online': is_online,
                    'last_seen': act.get('last_seen') or format_datetime(client.get('last_seen', 0)),
                    'uptime_formatted': act.get('uptime_formatted', '-'),
                    'vendor': act.get('vendor') or client.get('oui', ''),
                    'ap': act.get('ap', '')
                })
                
            # Add any currently active clients not in user list
            for mac_lower, act in active_map.items():
                if mac_lower not in seen_macs:
                    clients.append({
                        'mac': act.get('mac', ''),
                        'name': act.get('name') or act.get('hostname', ''),
                        'hostname': act.get('hostname', ''),
                        'ip': act.get('ip', ''),
                        'type': 'LAN' if act.get('is_wired') else 'WiFi',
                        'is_online': True,
                        'last_seen': act.get('last_seen', ''),
                        'uptime_formatted': act.get('uptime_formatted', '-'),
                        'vendor': act.get('vendor', ''),
                        'ap': act.get('ap', '')
                    })
                    
            print(json.dumps(clients))
            sys.exit(0)

    except Exception as e:
        print(json.dumps({"success": False, "message": str(e)}))
        sys.exit(1)
