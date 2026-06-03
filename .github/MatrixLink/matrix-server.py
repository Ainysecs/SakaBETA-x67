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

# --- CONFIG ---
HOST = '0.0.0.0'
PORT = 5555
BUFFER_SIZE = 4096

clientes_conectados = []
lista_lock = threading.Lock()

def clear_screen() -> None:
    os.system('cls' if os.name == 'nt' else 'clear')

def broadcast(mensagem: bytes, client_origem: socket.socket) -> None:
    with lista_lock:
        clientes_mortos = []
        
        for cliente in clientes_conectados:
            if cliente != client_origem:
                try:
                    cliente.sendall(mensagem)
                except (OSError, ConnectionResetError):
                    clientes_mortos.append(cliente)
        
        for morto in clientes_mortos:
            if morto in clientes_conectados:
                clientes_conectados.remove(morto)
                try:
                    morto.close()
                except Exception:
                    pass

def gerenciar_cliente(client_socket: socket.socket, endereco: tuple) -> None:
    print(f"{Color.USER}📡 [Nó Ativo]: {endereco[0]}:{endereco[1]} entrou na Matrix.{Color.RESET}")
    
    while True:
        try:
            mensagem = client_socket.recv(BUFFER_SIZE)
            if not mensagem: 
                break
            broadcast(mensagem, client_socket)
                
        except (ConnectionResetError, ConnectionAbortedError):
            break
        except Exception as e:
            print(f"{Color.SYS}⚠️ [Aviso]: Erro inesperado na conexão de {endereco[0]}: {e}{Color.RESET}")
            break

    print(f"{Color.DANGER}❌ [Desconectado]: {endereco[0]} quebrou o link.{Color.RESET}")
    
    with lista_lock:
        if client_socket in clientes_conectados:
            clientes_conectados.remove(client_socket)
            print(f"{Color.FRIEND}👥 [Status]: {len(clientes_conectados)} agentes restantes na teia.{Color.RESET}")
    
    try:
        client_socket.close()
    except Exception:
        pass

def iniciar_servidor() -> None:
    clear_screen()
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    
    try:
        server.bind((HOST, PORT))
        server.listen()
        print(f"{Color.SYS}=================================================={Color.RESET}")
        print(f"{Color.USER} 🌐 MATRIX-LINK HUB CENTRAL RODANDO NA PORTA {PORT} {Color.RESET}")
        print(f"{Color.SYS}  Aguardando conexões de clientes na rede... {Color.RESET}")
        print(f"{Color.SYS}=================================================={Color.RESET}\n")
    except Exception as e:
        print(f"{Color.DANGER}🛑 [Erro Crítico]: Falha ao vincular a porta {PORT}: {e}{Color.RESET}")
        sys.exit(1)

    while True:
        try:
            client_socket, endereco = server.accept()
            with lista_lock:
                clientes_conectados.append(client_socket)
                total_atual = len(clientes_conectados)
                
            print(f"{Color.FRIEND}👥 [Status]: {total_atual} agentes conectados à rede.{Color.RESET}")
            
            thread = threading.Thread(
                target=gerenciar_cliente, 
                args=(client_socket, endereco), 
                daemon=True
            )
            thread.start()
            
        except KeyboardInterrupt:
            print(f"\n{Color.DANGER}🛑 [Desligando]: Servidor central encerrado pelo operador.{Color.RESET}")
            break
        except Exception as e:
            print(f"{Color.DANGER}⚠️ [Erro no Loop Principal]: {e}{Color.RESET}")

if __name__ == "__main__":
    iniciar_servidor()
