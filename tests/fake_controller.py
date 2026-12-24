"""A UniFi OS console for the tests: HTTPS, login with a session cookie, clients that can be changed."""
import http.server
import json
import os
import ssl
import subprocess
import tempfile
import threading
import time


class FakeController:
    def __init__(self, user='loxberry', password='secret'):
        self.user, self.password = user, password
        self.clients, self.down, self.logins = {}, False, 0
        folder = tempfile.mkdtemp()
        cert = os.path.join(folder, 'cert.pem')
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '2', '-subj', '/CN=localhost',
                        '-keyout', cert + '.key', '-out', cert], check=True, capture_output=True)
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def answer(self, code, data, cookie=None):
                body = json.dumps(data).encode()
                self.send_response(code)
                if cookie:
                    self.send_header('Set-Cookie', cookie)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self):
                data = json.loads(self.rfile.read(int(self.headers.get('Content-Length') or 0)) or b'{}')
                if self.path != '/api/auth/login':
                    return self.answer(200 if self.path == '/api/auth/logout' else 404, {})
                outer.logins += 1
                if outer.down or (data.get('username'), data.get('password')) != (outer.user, outer.password):
                    return self.answer(503 if outer.down else 401, {})
                self.answer(200, {}, 'TOKEN=abc; Path=/')

            def do_GET(self):
                if outer.down or 'TOKEN=abc' not in (self.headers.get('Cookie') or ''):
                    return self.answer(503 if outer.down else 401, {})
                if self.path == '/proxy/network/api/s/default/stat/device':
                    return self.answer(200, {'data': [{'mac': 'aa:aa:aa:aa:aa:01', 'name': 'AP Flur'}]})
                if self.path == '/proxy/network/api/s/default/stat/sta':
                    return self.answer(200, {'data': list(outer.clients.values())})
                self.answer(404, {})

        self.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert, cert + '.key')
        self.server.socket = context.wrap_socket(self.server.socket, server_side=True)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def arrive(self, mac):
        self.clients[mac] = {'mac': mac, 'ip': '192.0.2.10', 'essid': 'Home', 'ap_mac': 'aa:aa:aa:aa:aa:01',
                             'rssi': 40, 'uptime': 60, 'last_seen': int(time.time())}

    def leave(self, mac):
        self.clients.pop(mac, None)

    def close(self):
        self.server.shutdown()
        self.server.server_close()
