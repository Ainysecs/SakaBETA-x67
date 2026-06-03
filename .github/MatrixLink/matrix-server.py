import socket
import threading
import sys

HOST = '0.0.0.0'
PORT = 5555
BUFFER_SIZE = 2048

clientes_conectados = []
lista_lock = threading.Lock()

def broadcast(mensagem: bytes, client_origem: socket.socket) -> None:
    """Envia a mensagem recebida para todos os clientes, exceto para quem enviou."""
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
                except:
                    pass

def gerenciar_cliente(client_socket: socket.socket, endereco: tuple) -> None:
    """Thread dedicada a escutar um cliente específico."""
    print(f"📡 [Link Ativo]: {endereco[0]}:{endereco[1]} entrou na Matrix.")
    
    while True:
        try:
            mensagem = client_socket.recv(BUFFER_SIZE)
            if not mensaje:
                break
            
            broadcast(mensagem, client_socket)
                
        except (ConnectionResetError, ConnectionAbortedError):
            break
        except Exception as e:
            print(f"⚠️ [Aviso]: Erro inesperado na conexão {endereco[0]}: {e}")
            break

    print(f"❌ [Desconectado]: {endereco[0]} quebrou o link.")
    with lista_lock:
        if client_socket in clientes_conectados:
            clientes_conectados.remove(client_socket)
    
    try:
        client_socket.close()
    } except:
        pass

def iniciar_servidor() -> None:
    """Inicializa o switch central da MatrixLink."""
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    
    try:
        server.bind((HOST, PORT))
        server.listen()
        print("==================================================")
        print(f" 🌐 MATRIX-LINK HUB CENTRAL RODANDO NA PORTA {PORT} ")
        print("  Aguardando conexões de clientes na rede local... ")
        print("==================================================")
    except Exception as e:
        print(f"🛑 [Erro Crítico]: Falha ao abrir a porta {PORT}: {e}")
        sys.exit(1)

    while True:
        try:
            client_socket, endereco = server.accept()
            
            with lista_lock:
                clientes_conectados.append(client_socket)
                total_atual = len(clientes_conectados)
                
            print(f"👥 [Status]: {total_atual} agentes conectados na teia.")
            
            thread = threading.Thread(
                target=gerenciar_cliente, 
                args=(client_socket, endereco), 
                daemon=True
            )
            thread.start()
            
        except KeyboardInterrupt:
            print("\n🛑 [Desligando]: Servidor central encerrado pelo operador.")
            break
        except Exception as e:
            print(f"⚠️ [Erro no Loop Principal]: {e}")

if __name__ == "__main__":
    iniciar_servidor()
