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

    If `port` is 0, the OS will pick an available ephemeral port. The function
    returns a tuple `(thread, port)` where `port` is the actual bound port.
    """
    class HandlerFactory:
        def __init__(self, received):
            self.received = received
        def __call__(self, *args, **kwargs):
            return _Handler(self.received, *args, **kwargs)

    # Create the server up-front so we can observe the actual bound port.
    server = socketserver.TCPServer(("localhost", port), HandlerFactory(received_list))
    actual_port = server.server_address[1]

    def _run_once():
        with server:
            server.handle_request()

    t = threading.Thread(target=_run_once, daemon=True)
    t.start()
    return t, actual_port
