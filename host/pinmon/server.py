"""A loopback-only, read-only JSON endpoint."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
import socket
import json


def create_server(store, port=8765):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/api/snapshot":
                self.send_error(404)
                return
            payload = json.dumps(store.snapshot(), allow_nan=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            try:
                self.wfile.write(payload)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def log_message(self, *args):
            pass

    class CollectorServer(ThreadingHTTPServer):
        allow_reuse_address=os.name!='nt'
        def server_bind(self):
            if os.name=='nt':self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            super().server_bind()
    return CollectorServer(("127.0.0.1", port), Handler)
