import socket
import threading
import sys
import os
import json
import time
from datetime import datetime
from typing import Tuple

BUFFER_SIZE = 2048
ENCODING = 'utf-8'
DEFAULT_PORT = 5555

C_USER = '\033[92m'     # Verde
C_FRIEND = '\033[96m'   # Ciano
C_SYS = '\033[93m'      # Amarelo
C_PANIC = '\033[97m'    # Branco para o disfarce
C_RESET = '\033[0m'     # Reset

class ChatClient:
    """Cliente de chat TCP clandestino, anti-professor e otimizado com comandos internos."""

    def __init__(self, host: str, username: str, port: int = DEFAULT_PORT):
        self.server_address: Tuple[str, int] = (host, port)
        self.username = username
        self.client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.is_running = False
        self.local_history: list[str] = []

    def limpar_tela(self) -> None:
        """Limpa o terminal rapidamente."""
        os.system('cls' if os.name == 'nt' else 'clear')

    def acionar_panic_button(self) -> None:
        """Limpa a tela e injeta uma tela de carregamento falsa do sistema para enganar curiosos."""
        self.limpar_tela()
        print(f"{C_PANIC}Microsoft Windows [Versão 10.0.19045]")
        print("(c) Microsoft Corporation. Todos os direitos reservados.\n")
        print("C:\\Windows\\system32> chkdsk /f /r")
        print("O tipo do sistema de arquivos é NTFS.")
        print("Desmontando volume para varredura de clusters danificados...")
        print("Estágio 1: Examinando a estrutura básica do sistema de arquivos... 27% concluído.")

    def exibir_ajuda(self) -> None:
        """Exibe o manual secreto de comandos locais."""
        print(f"\n{C_SYS}═══ COMANDOS OCULTOS DA MATRIX ═══{C_RESET}")
        print(f"{C_USER}/limpar{C_RESET}    -> Limpa o histórico visual da tela.")
        print(f"{C_USER}/panic{C_RESET}     -> Ativa o disfarce de prompt do Windows imediato.")
        print(f"{C_USER}/historico{C_RESET} -> Reconstrói as últimas mensagens caso tenha limpado.")
        print(f"{C_USER}/sair{C_RESET}      -> Desconecta do servidor de forma limpa.")
        print(f"{C_SYS}══════════════════════════════════{C_RESET}\n")

    def connect(self) -> None:
        """Estabelece conexão com o servidor e inicia as threads."""
        try:
            self.client_socket.connect(self.server_address)
            self.is_running = True
            self.limpar_tela()
            print(f"{C_SYS}🤖 [MatrixLink]: Conexão estabelecida com {self.server_address[0]}!{C_RESET}")
            print(f"{C_SYS}💡 Digite {C_USER}/help{C_SYS} para ver os comandos de camuflagem.{C_RESET}\n")

            receive_thread = threading.Thread(target=self._receive_messages, daemon=True)
            receive_thread.start()

            self._handle_user_input()

        except ConnectionRefusedError:
            print(f"\n{C_SYS}❌ [Erro]: Servidor offline ou porta fechada pelo firewall.{C_RESET}")
        except socket.gaierror:
            print(f"\n{C_SYS}❌ [Erro]: O endereço de IP ou Link fornecido é inválido.{C_RESET}")
        except Exception as e:
            print(f"\n{C_SYS}❌ [Erro]: Falha crítica: {e}{C_RESET}")
        finally:
            self.disconnect()

    def _receive_messages(self) -> None:
        """Escuta mensagens do servidor continuamente sem quebrar a digitação do usuário."""
        buffer = ""

        while self.is_running:
            try:
                raw_data = self.client_socket.recv(BUFFER_SIZE).decode(ENCODING)

                if not raw_data:
                    print(f"\n{C_SYS}⚠️ [Sistema]: O servidor central encerrou a sessão.{C_RESET}")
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
                        self.local_history.append(mensagem_formatada)

                    except json.JSONDecodeError:
                        mensagem_formatada = f"{C_SYS}>> {linha}{C_RESET}"
                        self.local_history.append(mensagem_formatada)

                    if len(self.local_history) > 50:
                        self.local_history.pop(0)

                    prompt_atual = f"{C_USER}[{self.username}]:{C_RESET} "
                    sys.stdout.write(f"\r\033[K{mensagem_formatada}\n")
                    sys.stdout.write(prompt_atual)
                    sys.stdout.flush()

            except (ConnectionResetError, ConnectionAbortedError):
                print(f"\n{C_SYS}❌ [Sistema]: Link de comunicação perdido com o servidor.{C_RESET}")
                self.is_running = False
                break
            except OSError:
                break

    def _handle_user_input(self) -> None:
        """Captura as mensagens do terminal, gerencia comandos locais e envia JSON estruturado."""
        while self.is_running:
            try:
                prompt_atual = f"{C_USER}[{self.username}]:{C_RESET} "
                sys.stdout.write(prompt_atual)
                sys.stdout.flush()
                
                mensagem = input().strip()

                if not mensagem:
                    continue
                
                comando_check = mensagem.lower()

                if comando_check == '/sair':
                    self.is_running = False
                    break
                elif comando_check == '/limpar':
                    self.limpar_tela()
                    continue
                elif comando_check == '/help':
                    self.exibir_ajuda()
                    continue
                elif comando_check == '/panic':
                    self.acionar_panic_button()
                    continue
                elif comando_check == '/historico':
                    self.limpar_tela()
                    print(f"{C_SYS}📜 --- Histórico Recuperado da Sessão ---{C_RESET}")
                    for msg in self.local_history:
                        print(msg)
                    print(f"{C_SYS}─────────────────────────────────────────{C_RESET}\n")
                    continue

                hora = datetime.now().strftime("%H:%M")
                sys.stdout.write(f"\033[F\r\033[K{C_USER}[{hora}] Você:{C_RESET} {mensagem}\n")

                pacote = json.dumps({"user": self.username, "msg": mensagem}) + "\n"
                self.client_socket.send(pacote.encode(ENCODING))

            except KeyboardInterrupt:
                print(f"\n{C_SYS}🛑 [Sistema]: Desconexão via atalho físico. Saindo...{C_RESET}")
                self.is_running = False
                break
            except Exception as e:
                print(f"\n{C_SYS}❌ [Erro]: Falha ao processar comando de rede: {e}{C_RESET}")
                break

    def disconnect(self) -> None:
        """Fecha os canais de sockets e encerra o processo de forma silenciosa."""
        self.is_running = False
        try:
            self.client_socket.close()
        except Exception:
            pass
        sys.exit(0)

if __name__ == "__main__":
    os.system('cls' if os.name == 'nt' else 'clear')
    print(f"{C_USER}========================================")
    print(f"   🕶️  MATRIX-LINK CLIENT v3.0 (GLOBAL)  ")
    print(f"========================================{C_RESET}\n")
    print(f"{C_SYS}💡 Dica Ngrok: Você pode colar o link inteiro (ex: 0.tcp.ngrok.io:12345){C_RESET}\n")

    nome_usuario = input("Identificação no terminal (Apelido): ").strip()
    if not nome_usuario:
        nome_usuario = "Anon_" + str(int(time.time()))[-4:]
        
    ip_input = input("IP ou Link do Host (Enter para Localhost): ").strip()
    
    if ":" in ip_input:
        # Se o usuário colou um link com porta (ex: 4.tcp.ngrok.io:15555)
        try:
            ip_destino, port_str = ip_input.split(":", 1)
            porta_destino = int(port_str)
        except ValueError:
            print(f"{C_SYS}⚠️ Link malformado, caindo para o padrão.{C_RESET}")
            ip_destino = "127.0.0.1"
            porta_destino = DEFAULT_PORT
    else:
        ip_destino = ip_input if ip_input else "127.0.0.1"
        port_input = input("Porta de Escuta (Enter para 5555): ").strip()
        porta_destino = int(port_input) if port_input.isdigit() else DEFAULT_PORT
    
    cliente = ChatClient(host=ip_destino, username=nome_usuario, port=porta_destino)
    cliente.connect()
