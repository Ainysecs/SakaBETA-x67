import logging
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

# Usa o mesmo padrão de logger do seu projeto
logger = logging.getLogger('saka.keep_alive')

class Handler(BaseHTTPRequestHandler):
    # Responde ao UptimeRobot (pings rápidos)
    def do_HEAD(self):
        self.send_response(200)
        self.send_header("Content-type", "text/plain; charset=utf-8")
        self.end_headers()

    # Responde a acessos normais pelo navegador
    def do_GET(self):
        self.do_HEAD() # Reaproveita a lógica do HEAD
        # Adicionei um brilho na resposta, afinal é o Saka ✨
        self.wfile.write("Saka is alive! 💅✨".encode('utf-8'))

    # Silencia os logs no terminal para não poluir o console
    def log_message(self, format, *args):
        pass

def run_server():
    # Pega a porta exigida pelo Render, ou usa 8080 por padrão
    port = int(os.environ.get("PORT", 8080))
    
    try:
        # ThreadingHTTPServer evita gargalos se receber vários pings simultâneos
        server = ThreadingHTTPServer(('0.0.0.0', port), Handler)
        logger.info(f"🌐 Servidor Keep-Alive rodando suavemente na porta {port}...")
        server.serve_forever()
    except Exception as e:
        logger.error(f"❌ Falha ao iniciar o servidor Keep-Alive na porta {port}: {e}")

def keep_alive():
    # daemon=True faz com que o servidor desligue sozinho se o bot principal cair
    t = Thread(target=run_server, daemon=True)
    t.start()