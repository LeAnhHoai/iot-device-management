import threading
import http.server
import socketserver
import json
import time
from mcp_client import McpClient
from utilities import AppLogger

PORT = 9010
received = []

class Handler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get('content-length', 0))
        body = self.rfile.read(length)
        try:
            received.append(json.loads(body))
        except Exception:
            received.append({'raw': body.decode('utf-8', errors='ignore')})
        self.send_response(201)
        self.end_headers()

    def log_message(self, format, *args):
        return


def start_server():
    with socketserver.TCPServer(("", PORT), Handler) as httpd:
        httpd.handle_request()  # handle a single request then exit


def test_integration_local_stub():
    logger = AppLogger(lambda m: None)
    t = threading.Thread(target=start_server, daemon=True)
    t.start()
    client = McpClient(logger=logger)
    client.url = f'http://localhost:{PORT}'
    client.token = None

    client.publish_event('device.provisioned', {'deviceId': 'integration-1'})
    time.sleep(0.5)

    assert len(received) == 1
    data = received[0]
    assert data.get('eventType') if isinstance(data, dict) else data

