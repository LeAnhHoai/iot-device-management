import threading
import http.server
import socketserver
import json

class _Handler(http.server.BaseHTTPRequestHandler):
    def __init__(self, received, *args, **kwargs):
        self._received = received
        super().__init__(*args, **kwargs)

    def do_POST(self):
        length = int(self.headers.get('content-length', 0))
        body = self.rfile.read(length)
        try:
            self._received.append(json.loads(body))
        except Exception:
            self._received.append({'raw': body.decode('utf-8', errors='ignore')})
        self.send_response(201)
        self.end_headers()

    def log_message(self, format, *args):
        return


def start_server(port, received_list):
    """Start a temporary HTTP server that handles a single POST request.

    The function starts a daemon thread that will accept one request and then exit.
    """
    class HandlerFactory:
        def __init__(self, received):
            self.received = received
        def __call__(self, *args, **kwargs):
            return _Handler(self.received, *args, **kwargs)

    def _run_once():
        with socketserver.TCPServer(("", port), HandlerFactory(received_list)) as httpd:
            httpd.handle_request()

    t = threading.Thread(target=_run_once, daemon=True)
    t.start()
    return t
