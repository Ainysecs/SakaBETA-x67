import socket
import threading
import sys
import os
import json
import time
import base64
import hashlib
from datetime import datetime
from typing import Tuple, Set, List

# --- CONFIG ---
BUFFER_SIZE = 4096
ENCODING = 'utf-8'
DEFAULT_PORT = 5555

# --- CORES ---
class Color:
    USER = '\033[92m'    # Verde
    FRIEND = '\033[96m'  # Ciano
    SYS = '\033[93m'     # Amarelo
    PANIC = '\033[97m'   # Branco
    DANGER = '\033[91m'  # Vermelho
    RESET = '\033[0m'    # Reset

# --- CRIPTOGRAFIA ---
class NativeCipher:
    @staticmethod
    def _rc4(data: bytes, key: bytes) -> bytes:
        S = list(range(256))
        j = 0
        out = bytearray()
        
        for i in range(256):
            j = (j + S[i] + key[i % len(key)]) % 256
            S[i], S[j] = S[j], S[i]
            
        i = j = 0
        for char in data:
            i = (i + 1) % 256
            j = (j + S[i]) % 256
            S[i], S[j] = S[j], S[i]
            out.append(char ^ S[(S[i] + S[j]) % 256])
            
        return bytes(out)

    @classmethod
    def encrypt(cls, text: str, password: str) -> str:
        if not password: return text
        key = hashlib.sha256(password.encode(ENCODING)).digest()
        encrypted_bytes = cls._rc4(text.encode(ENCODING), key)
        return base64.b64encode(encrypted_bytes).decode(ENCODING)

    @classmethod
    def decrypt(cls, b64_text: str, password: str) -> str:
        if not password: return b64_text
        try:
            key = hashlib.sha256(password.encode(ENCODING)).digest()
            encrypted_bytes = base64.b64decode(b64_text)
            return cls._rc4(encrypted_bytes, key).decode(ENCODING)
        except Exception:
            return "🔐 [Mensagem Criptografada - Ilegível/Senha Incorreta]"


# --- KERNEL ---
class ChatClient:
    def __init__(self, host: str, port: int, username: str, secret_key: str):
        self.server_address: Tuple[str, int] = (host, port)
        self.username: str = username
        self.secret_key: str = secret_key
        self.client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        
        self.is_running: bool = False
        self.local_history: List[str] = []
        self.active_users: Set[str] = set()

    @staticmethod
    def clear_screen() -> None:
        os.system('cls' if os.name == 'nt' else 'clear')

    def trigger_panic_button(self) -> None:
        self.clear_screen()
        print(f"{Color.PANIC}Microsoft Windows [versão 10.0.19045]")
        print("(c) Microsoft Corporation. Todos os direitos reservados.\n")
        print("C:\\Windows\\system32> chkdsk /f /r")
        print("O tipo do sistema de arquivos é NTFS.")
        print("Desmontando o volume para verificação de clusters defeituosos...")
        print("Estágio 1: Examinando a estrutura básica do sistema de arquivos... 27% concluído.")

    def display_help(self) -> None:
        print(f"\n{Color.SYS}═══ COMANDOS OCULTOS DO TERMINAL ═══{Color.RESET}")
        print(f"{Color.USER}/clear{Color.RESET}   -> Limpa o histórico visual do chat na sua tela.")
        print(f"{Color.USER}/panic{Color.RESET}   -> Disfarça o terminal como um prompt do Windows instantaneamente.")
        print(f"{Color.USER}/history{Color.RESET} -> Recupera e exibe as últimas 50 mensagens.")
        print(f"{Color.USER}/info{Color.RESET}    -> Lista todos os usuários ativos detectados nesta sessão.")
        print(f"{Color.USER}/quit{Color.RESET}    -> Desconecta da rede com segurança.")
        print(f"{Color.SYS}════════════════════════════════════{Color.RESET}\n")

    def display_info(self) -> None:
        print(f"\n{Color.SYS}👥 --- Inteligência de Rede ---{Color.RESET}")
        print(f"Total de Nós Únicos Detectados: {len(self.active_users) + 1}")
        print(f"[{self.username}] (Você)")
        for user in sorted(self.active_users):
            print(f"[{user}]")
        print(f"{Color.SYS}───────────────────────────────{Color.RESET}\n")

    def connect(self) -> None:
        try:
            self.client_socket.connect(self.server_address)
            self.is_running = True
            self.clear_screen()
            
            print(f"{Color.SYS}🤖 [Conexão Estabelecida]: Conectado a {self.server_address[0]}:{self.server_address[1]}{Color.RESET}")
            if self.secret_key:
                print(f"{Color.DANGER}🔒 [Segurança]: Criptografia de Ponta a Ponta Ativada.{Color.RESET}")
            print(f"{Color.SYS}💡 Digite {Color.USER}/help{Color.SYS} para ver os comandos ocultos.{Color.RESET}\n")

            receive_thread = threading.Thread(target=self._receive_messages, daemon=True)
            receive_thread.start()

            self._handle_user_input()

        except ConnectionRefusedError:
            print(f"\n{Color.DANGER}❌ [Erro de Rede]: O Servidor está offline ou a conexão foi bloqueada pelo firewall.{Color.RESET}")
        except Exception as e:
            print(f"\n{Color.DANGER}❌ [Erro Crítico]: {e}{Color.RESET}")
        finally:
            self.disconnect()

    def _receive_messages(self) -> None:
        buffer = ""

        while self.is_running:
            try:
                raw_data = self.client_socket.recv(BUFFER_SIZE).decode(ENCODING)

                if not raw_data:
                    print(f"\n{Color.SYS}⚠️ [Sistema]: O Servidor encerrou a conexão.{Color.RESET}")
                    self.is_running = False
                    break

                buffer += raw_data

                while "\n" in buffer:
                    linha, buffer = buffer.split("\n", 1)
                    if not linha.strip():
                        continue

                    try:
                        packet = json.loads(linha)
                        friend_name = packet.get("user", "Desconhecido")
                        encrypted_msg = packet.get("msg", "")
                        
                        if friend_name != self.username and friend_name != "Desconhecido":
                            self.active_users.add(friend_name)

                        if friend_name == self.username:
                            continue

                        decrypted_msg = NativeCipher.decrypt(encrypted_msg, self.secret_key)
                        timestamp = datetime.now().strftime("%H:%M")

                        formatted_msg = f"{Color.FRIEND}[{timestamp}] {friend_name}:{Color.RESET} {decrypted_msg}"
                        self.local_history.append(formatted_msg)

                    except json.JSONDecodeError:
                        formatted_msg = f"{Color.SYS}>> {linha}{Color.RESET}"
                        self.local_history.append(formatted_msg)

                    if len(self.local_history) > 50:
                        self.local_history.pop(0)

                    current_prompt = f"{Color.USER}[{self.username}]:{Color.RESET} "
                    sys.stdout.write(f"\r\033[K{formatted_msg}\n")
                    sys.stdout.write(current_prompt)
                    sys.stdout.flush()

            except (ConnectionResetError, ConnectionAbortedError):
                print(f"\n{Color.DANGER}❌ [Sistema]: A conexão com o servidor central foi perdida.{Color.RESET}")
                self.is_running = False
                break
            except OSError:
                break

    def _handle_user_input(self) -> None:
        while self.is_running:
            try:
                current_prompt = f"{Color.USER}[{self.username}]:{Color.RESET} "
                sys.stdout.write(current_prompt)
                sys.stdout.flush()
                
                message = input().strip()

                if not message:
                    continue
                
                cmd_check = message.lower()

                # --- COMANDOS ---
                if cmd_check in ('/quit', '/exit'):
                    self.is_running = False
                    break
                elif cmd_check == '/clear':
                    self.clear_screen()
                    continue
                elif cmd_check == '/help':
                    self.display_help()
                    continue
                elif cmd_check == '/panic':
                    self.trigger_panic_button()
                    continue
                elif cmd_check == '/info':
                    self.display_info()
                    continue
                elif cmd_check == '/history':
                    self.clear_screen()
                    print(f"{Color.SYS}📜 --- Histórico da Sessão Recuperado ---{Color.RESET}")
                    for msg in self.local_history:
                        print(msg)
                    print(f"{Color.SYS}─────────────────────────────────────────{Color.RESET}\n")
                    continue

                timestamp = datetime.now().strftime("%H:%M")
                sys.stdout.write(f"\033[F\r\033[K{Color.USER}[{timestamp}] Você:{Color.RESET} {message}\n")

                encrypted_body = NativeCipher.encrypt(message, self.secret_key)
                payload = json.dumps({"user": self.username, "msg": encrypted_body}) + "\n"
                
                self.client_socket.send(payload.encode(ENCODING))

            except KeyboardInterrupt:
                print(f"\n{Color.DANGER}🛑 [Sistema]: Interrupção manual detectada. Saindo da rede...{Color.RESET}")
                self.is_running = False
                break
            except Exception as e:
                print(f"\n{Color.DANGER}❌ [Erro]: Falha ao processar o comando de envio: {e}{Color.RESET}")
                break

    def disconnect(self) -> None:
        self.is_running = False
        try:
            self.client_socket.close()
        except Exception:
            pass
        sys.exit(0)


# --- BOOT ---
if __name__ == "__main__":
    ChatClient.clear_screen()
    print(f"{Color.USER}========================================")
    print(f"    🕶️  MATRIX-LINK CLIENT PRO  ")
    print(f"========================================{Color.RESET}\n")
    
    print(f"{Color.SYS}=== GUIA DE CONEXÃO DO TÚNEL (Ngrok) ===")
    print(f"1. O Host roda o Ngrok na porta: {Color.PANIC}ngrok tcp 5555{Color.SYS}")
    print(f"2. O Ngrok gera um link de túnel: {Color.PANIC}0.tcp.ngrok.io:12345{Color.SYS}")
    print(f"3. Cole o link completo abaixo quando solicitado.")
    print(f"========================================{Color.RESET}\n")

    user_alias = input("ID do Terminal (Seu Apelido): ").strip()
    if not user_alias:
        user_alias = "Anon_" + str(int(time.time()))[-4:]
        
    host_input = input("IP/Link do Host (Aperte Enter para Localhost): ").strip()
    
    print(f"\n{Color.SYS}Deixe em branco para um chat público sem criptografia.{Color.RESET}")
    encryption_key = input("Chave de Criptografia (Senha da Sala): ").strip()
    
    if ":" in host_input:
        try:
            target_ip, port_str = host_input.split(":", 1)
            target_port = int(port_str)
        except ValueError:
            print(f"{Color.DANGER}⚠️ Link malformado, usando Localhost como padrão.{Color.RESET}")
            target_ip = "127.0.0.1"
            target_port = DEFAULT_PORT
    else:
        target_ip = host_input if host_input else "127.0.0.1"
        port_input = input(f"Porta Alvo (Aperte Enter para {DEFAULT_PORT}): ").strip()
        target_port = int(port_input) if port_input.isdigit() else DEFAULT_PORT
    
    client = ChatClient(
        host=target_ip, 
        port=target_port, 
        username=user_alias, 
        secret_key=encryption_key
    )
    client.connect()
