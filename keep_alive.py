import logging
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from typing import Any

logger = logging.getLogger('saka.keep_alive')

RAW_RESPONSE_MESSAGE: str = "Sakinha está respirando sem aparelhos! 💅✨"
ENCODING: str = "utf-8"

RESPONSE_BYTES: bytes = RAW_RESPONSE_MESSAGE.encode(ENCODING)
RESPONSE_LENGTH_STR: str = str(len(RESPONSE_BYTES))

class KeepAliveHandler(BaseHTTPRequestHandler):

    def _set_headers(self) -> None:
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"text/plain; charset={ENCODING}")
        self.send_header("Connection", "close")
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        self.send_header("Content-Length", RESPONSE_LENGTH_STR)
        self.end_headers()

    def do_HEAD(self) -> None:
        try:
            self._set_headers()
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self) -> None:
        try:
            self._set_headers()
            self.wfile.write(RESPONSE_BYTES)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, format_str: str, *args: Any) -> None:
        pass 

class ReuseAddressServer(ThreadingHTTPServer):
    allow_reuse_address = True

def run_server() -> None:
    host = "0.0.0.0"
    
    port_env = os.environ.get("PORT", "8080")
    try:
        port = int(port_env)
    except ValueError:
        logger.warning(f"⚠️ Variável de ambiente PORT '{port_env}' é inválida. Utilizando fallback para a porta 8080.")
        port = 8080

    try:
        with ReuseAddressServer((host, port), KeepAliveHandler) as server:
            logger.info(f"🌐 Servidor Keep-Alive ativado com sucesso em http://{host}:{port}")
            server.serve_forever()
    except Exception as e:
        logger.exception(f"❌ Erro crítico na execução do servidor Keep-Alive: {e}")

def keep_alive() -> Thread:
    thread = Thread(
        target=run_server, 
        name="SakaKeepAliveThread", 
        daemon=True
    )
    thread.start()
    return thread
