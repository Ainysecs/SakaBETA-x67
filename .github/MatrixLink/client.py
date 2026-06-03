import socket
import threading
import sys
import os
import json
from datetime import datetime
from typing import Tuple

BUFFER_SIZE = 1024
ENCODING = 'utf-8'
DEFAULT_PORT = 5555

C_USER = '\033[92m'   
C_FRIEND = '\033[96m'   
C_SYS = '\033[93m'      
C_RESET = '\033[0m'    

class ChatClient:
    """Cliente de chat TCP furtivo, colorido e orientado a objetos."""

    def __init__(self, host: str, username: str, port: int = DEFAULT_PORT):
        self.server_address: Tuple[str, int] = (host, port)
        self.username = username
        self.client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.is_running = False

    def limpar_tela(self):
        """Limpa o terminal (útil caso o professor se aproxime)."""
        os.system('cls' if os.name == 'nt' else 'clear')

    def connect(self) -> None:
        """Estabelece conexão com o servidor e inicia as threads."""
        try:
            self.client_socket.connect(self.server_address)
            self.is_running = True
            self.limpar_tela()
            print(f"{C_SYS}✅ [Sistema]: Conectado ao servidor {self.server_address[0]}!{C_RESET}\n")

            receive_thread = threading.Thread(target=self._receive_messages, daemon=True)
            receive_thread.start()

            self._handle_user_input()

        except ConnectionRefusedError:
            print(f"\n{C_SYS}❌ [Erro]: Conexão recusada. O servidor está ligado?{C_RESET}")
        except socket.gaierror:
            print(f"\n{C_SYS}❌ [Erro]: IP ou Hostname inválido.{C_RESET}")
        except Exception as e:
            print(f"\n{C_SYS}❌ [Erro]: Falha inesperada: {e}{C_RESET}")
        finally:
            self.disconnect()

    def _receive_messages(self) -> None:
        """Escuta mensagens do servidor de forma contínua e as decodifica."""
        prompt_atual = f"{C_USER}[{self.username}]:{C_RESET} "
        buffer = ""
        
        while self.is_running:
            try:
                raw_data = self.client_socket.recv(BUFFER_SIZE).decode(ENCODING)
                
                if not raw_data:
                    print(f"\n{C_SYS}⚠️ [Sistema]: O servidor encerrou a conexão.{C_RESET}")
                    self.is_running = False
                    break
                
                buffer += raw_data
                
                while "\n" in buffer:
                    linha, buffer = buffer.split("\n", 1)
                    if not linha.strip():
                        continue
                        
                    try:
                        pacote = json.loads(linha)
                        amigo_nome = pacote.get("user", "Desconhecido")
                        mensagem = pacote.get("msg", "")
                        hora = datetime.now().strftime("%H:%M")
                        
                        if amigo_nome == self.username:
                            continue
                            
                        mensagem_formatada = f"{C_FRIEND}[{hora}] {amigo_nome}:{C_RESET} {mensagem}"
                        
                    except json.JSONDecodeError:
                        mensagem_formatada = f"{C_SYS}>> {linha}{C_RESET}"

                    sys.stdout.write(f"\r\033[K{mensagem_formatada}\n")
                    sys.stdout.write(prompt_atual)
                    sys.stdout.flush()

            except (ConnectionResetError, ConnectionAbortedError):
                print(f"\n{C_SYS}❌ [Sistema]: Conexão perdida abruptamente.{C_RESET}")
                self.is_running = False
                break
            except OSError:
                break

    def _handle_user_input(self) -> None:
        """Captura as mensagens do terminal e as envia empacotadas em JSON."""
        print(f"{C_SYS}💡 Dicas Furtivas:{C_RESET}")
        print(f"{C_SYS} - Digite '/limpar' para limpar a tela instantaneamente.{C_RESET}")
        print(f"{C_SYS} - Digite '/sair' para fechar o chat.{C_RESET}\n")
        
        prompt_atual = f"{C_USER}[{self.username}]:{C_RESET} "
        
        while self.is_running:
            try:
                sys.stdout.write(prompt_atual)
                sys.stdout.flush()
                mensagem = input().strip()
                
                if not mensagem:
                    continue
                
                if mensagem.lower() == '/sair':
                    self.is_running = False
                    break
                elif mensagem.lower() == '/limpar':
                    self.limpar_tela()
                    continue
                
                hora = datetime.now().strftime("%H:%M")
                sys.stdout.write(f"\033[F\r\033[K{C_USER}[{hora}] Você:{C_RESET} {mensagem}\n")
                
                pacote = json.dumps({"user": self.username, "msg": mensagem}) + "\n"
                self.client_socket.send(pacote.encode(ENCODING))

            except KeyboardInterrupt:
                print(f"\n{C_SYS}🛑 [Sistema]: Interrupção (Ctrl+C). Saindo...{C_RESET}")
                self.is_running = False
                break
            except Exception as e:
                print(f"\n{C_SYS}❌ [Erro]: Falha ao enviar: {e}{C_RESET}")
                break

    def disconnect(self) -> None:
        """Encerra tudo de forma invisível e segura."""
        self.is_running = False
        try:
            self.client_socket.close()
        except Exception:
            pass
        sys.exit(0)

if __name__ == "__main__":
    os.system('cls' if os.name == 'nt' else 'clear')
    print(f"{C_SYS}=== 🕵️ MODO NINJA: INICIANDO CONEXÃO ==={C_RESET}\n")
    
    nome_usuario = input("Qual o seu nome/apelido? ").strip()
    if not nome_usuario:
        nome_usuario = "Anônimo"
        
    ip_input = input("IP do Servidor (Enter para localhost): ").strip()
    ip_destino = ip_input if ip_input else "127.0.0.1"
    
    cliente = ChatClient(host=ip_destino, username=nome_usuario)
    cliente.connect()
