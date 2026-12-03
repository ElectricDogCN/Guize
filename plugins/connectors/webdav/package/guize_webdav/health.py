"""Provide a WebDAV readiness endpoint using the existing plugin contract."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from time import monotonic

from .capabilities import observed_capabilities


HEALTH_PROBE_SECONDS = 0.65


def create_health_server(connector, locator: str, sample: bytes, port: int) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/health":
                self.send_error(404)
                return
            deadline = monotonic() + HEALTH_PROBE_SECONDS
            capabilities = observed_capabilities(connector, locator, sample, deadline=deadline)
            response = {"status": "READY" if capabilities else "UNAVAILABLE", "capabilities": capabilities}
            body = json.dumps(response, separators=(",", ":")).encode("utf-8")
            self.send_response(200 if capabilities else 503)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args):
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)
