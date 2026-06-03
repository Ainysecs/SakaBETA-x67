import socket
import threading
import sys

# --- CONFIG ---
HOST = '0.0.0.0'
PORT = 5555
BUFFER_SIZE = 4096

clientes_conectados = []
lista_lock = threading.Lock()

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
    print(f"📡 [Node Active]: {endereco[0]}:{endereco[1]} entered the Matrix.")
    
    while True:
        try:
            mensagem = client_socket.recv(BUFFER_SIZE)
            if not mensagem: 
                break
            broadcast(mensagem, client_socket)
                
        except (ConnectionResetError, ConnectionAbortedError):
            break
        except Exception as e:
            print(f"⚠️ [Warning]: Unexpected connection error from {endereco[0]}: {e}")
            break

    print(f"❌ [Disconnected]: {endereco[0]} dropped the link.")
    
    with lista_lock:
        if client_socket in clientes_conectados:
            clientes_conectados.remove(client_socket)
            print(f"👥 [Status]: {len(clientes_conectados)} agents remaining.")
    
    try:
        client_socket.close()
    except Exception:
        pass

def iniciar_servidor() -> None:
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    
    try:
        server.bind((HOST, PORT))
        server.listen()
        print("==================================================")
        print(f" 🌐 MATRIX-LINK CENTRAL HUB está rodando na porta {PORT} ")
        print("  Waiting for client connections... ")
        print("==================================================")
    except Exception as e:
        print(f"🛑 [Critical Error]: Failed to bind port {PORT}: {e}")
        sys.exit(1)

    while True:
        try:
            client_socket, endereco = server.accept()
            with lista_lock:
                clientes_conectados.append(client_socket)
                total_atual = len(clientes_conectados)
                
            print(f"👥 [Status]: {total_atual} agents connected to the grid.")
            
            thread = threading.Thread(
                target=gerenciar_cliente, 
                args=(client_socket, endereco), 
                daemon=True
            )
            thread.start()
            
        except KeyboardInterrupt:
            print("\n🛑 [Shutdown]: Central server terminated by operator.")
            break
        except Exception as e:
            print(f"⚠️ [Main Loop Error]: {e}")

if __name__ == "__main__":
    iniciar_servidor()
