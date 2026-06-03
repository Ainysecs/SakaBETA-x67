import socket
import threading

HOST = '0.0.0.0'
PORT = 5555
clientes_conectados = []

def gerenciar_cliente(client_socket, endereco):
    print(f"[+] Nova conexão de {endereco}")
    
    while True:
        try:
            mensagem = client_socket.recv(1024)
            if not mensagem:
                break
                
            for cliente in clientes_conectados:
                if cliente != client_socket:
                    try:
                        cliente.send(mensagem)
                    except:
                        clientes_conectados.remove(cliente)
                        
        except ConnectionResetError:
            break

    print(f"[-] Conexão encerrada com {endereco}")
    if client_socket in clientes_conectados:
        clientes_conectados.remove(client_socket)
    client_socket.close()

def iniciar_servidor():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind((HOST, PORT))
    server.listen()
    print(f"🚀 Servidor rodando na porta {PORT}...")

    while True:
        client_socket, endereco = server.accept()
        clientes_conectados.append(client_socket)
        
        thread = threading.Thread(target=gerenciar_cliente, args=(client_socket, endereco))
        thread.start()

if __name__ == "__main__":
    iniciar_servidor()
