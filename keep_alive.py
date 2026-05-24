from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
import os

class Handler(BaseHTTPRequestHandler):
    # Responde ao UptimeRobot sem enviar texto (O que ele exige agora)
    def do_HEAD(self):
        self.send_response(200)
        self.send_header("Content-type", "text/plain")
        self.end_headers()

    # Responde a acessos normais pelo navegador
    def do_GET(self):
        self.do_HEAD() # Reaproveita a lógica do HEAD
        self.wfile.write(b"Saka is alive!")

    # Silencia os logs no terminal para não poluir o console do seu bot
    def log_message(self, format, *args):
        pass

def run_server():
    # Pega a porta exigida pelo Render, ou usa 8080 por padrão
    port = int(os.environ.get("PORT", 8080))
    server = HTTPServer(('0.0.0.0', port), Handler)
    print(f"Servidor Keep-Alive rodando na porta {port}...")
    server.serve_forever()

def keep_alive():
    t = Thread(target=run_server)
    # daemon=True faz com que o servidor desligue sozinho se o bot principal cair
    t.daemon = True 
    t.start()
