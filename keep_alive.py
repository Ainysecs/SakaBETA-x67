from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
import logging

logger = logging.getLogger('saka.keep_alive')

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/plain")
        self.end_headers()
        self.wfile.write(b"Saka is alive!")

    def log_message(self, format, *args):
        return

def run_server():
    port = 8080
    server = HTTPServer(('0.0.0.0', port), Handler)
    logger.info(f"Keep-alive server running on port {port}")
    server.serve_forever()

def keep_alive():
    t = Thread(target=run_server)
    t.daemon = True
    t.start()
