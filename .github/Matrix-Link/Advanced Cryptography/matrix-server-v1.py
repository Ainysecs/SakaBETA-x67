import socket
import threading
import sys
import os

class Color:
    USER = '\033[92m'    # Verde
    FRIEND = '\033[96m'  # Ciano
    SYS = '\033[93m'     # Amarelo
    PANIC = '\033[97m'   # Branco
    DANGER = '\033[91m'  # Vermelho
    RESET = '\033[0m'    # Reset

# --- CONFIGURAÇÃO DO RELAY ---
HOST = '0.0.0.0'
PORT = 5555
BUFFER_SIZE = 4096

clientes_conectados = []
lista_lock = threading.Lock()

def clear_screen() -> None:
    os.system('cls' if os.name == 'nt' else 'clear')

def broadcast(mensagem: bytes, client_origem: socket.socket) -> None:
    """O servidor funciona como um espelho cego. Apenas reflete o tráfego."""
    with lista_lock:
        clientes_mortos = []

        for cliente in clientes_conectados:
            if cliente != client_origem:
                try:
                    cliente.sendall(mensagem)
                except (OSError, ConnectionResetError):
                    clientes_mortos.append(cliente)

        # Limpeza de threads fantasmas
        for morto in clientes_mortos:
            if morto in clientes_conectados:
                clientes_conectados.remove(morto)
                try:
                    morto.close()
                except Exception:
                    pass

def gerenciar_cliente(client_socket: socket.socket, endereco: tuple) -> None:
    print(f"{Color.USER}📡 [Nó Conectado]: {endereco[0]}:{endereco[1]} entrou no túnel.{Color.RESET}")

    while True:
        try:
            mensagem = client_socket.recv(BUFFER_SIZE)
            
            # Filtro anti-spam (ignora pacotes vazios)
            if not mensagem: 
                break
            
            # Métrica visual de tráfego no servidor (opcional para dar um feedback visual)
            # print(f"{Color.SYS}⚡ [Tráfego]: Roteando pacote de {len(mensagem)} bytes de {endereco[0]}{Color.RESET}")
            
            broadcast(mensagem, client_socket)

        except (ConnectionResetError, ConnectionAbortedError):
            break
        except Exception as e:
            print(f"{Color.SYS}⚠️ [Aviso]: Erro na rota de {endereco[0]}: {e}{Color.RESET}")
            break

    print(f"{Color.DANGER}❌ [Nó Desconectado]: {endereco[0]} quebrou o link.{Color.RESET}")

    with lista_lock:
        if client_socket in clientes_conectados:
            clientes_conectados.remove(client_socket)
            print(f"{Color.FRIEND}👥 [Status da Teia]: {len(clientes_conectados)} agente(s) online.{Color.RESET}")

    try:
        client_socket.close()
    except Exception:
        pass

def iniciar_servidor() -> None:
    clear_screen()
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    
    # Permite que a porta seja reutilizada imediatamente se o servidor reiniciar
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    try:
        server.bind((HOST, PORT))
        server.listen()
        print(f"{Color.SYS}=================================================={Color.RESET}")
        print(f"{Color.USER} 🌐 MATRIX-LINK [ADVANCED RELAY] - PORTA {PORT} {Color.RESET}")
        print(f"{Color.SYS}  Criptografia Nativa: [ATIVADA NAS PONTAS] {Color.RESET}")
        print(f"{Color.SYS}  Modo de Roteamento : [CEGO / ZERO-KNOWLEDGE] {Color.RESET}")
        print(f"{Color.SYS}=================================================={Color.RESET}\n")
        print(f"{Color.PANIC}Aguardando conexões de clientes na rede...{Color.RESET}\n")
    except Exception as e:
        print(f"{Color.DANGER}🛑 [Erro Crítico]: Falha ao vincular a porta {PORT}. Verifique se já está em uso: {e}{Color.RESET}")
        sys.exit(1)

    while True:
        try:
            client_socket, endereco = server.accept()
            with lista_lock:
                clientes_conectados.append(client_socket)
                total_atual = len(clientes_conectados)

            print(f"{Color.FRIEND}👥 [Status da Teia]: {total_atual} agente(s) conectados.{Color.RESET}")

            thread = threading.Thread(
                target=gerenciar_cliente, 
                args=(client_socket, endereco), 
                daemon=True
            )
            thread.start()

        except KeyboardInterrupt:
            print(f"\n{Color.DANGER}🛑 [Desligando]: Relay central encerrado pelo operador.{Color.RESET}")
            break
        except Exception as e:
            print(f"{Color.DANGER}⚠️ [Erro no Loop Principal]: {e}{Color.RESET}")

if __name__ == "__main__":
    iniciar_servidor()