import socket
import threading

def receber_mensagens(client_socket):
    while True:
        try:
            mensagem = client_socket.recv(1024).decode('utf-8')
            if not mensagem:
                break
            print(f"\n[Amigo]: {mensagem}")
            print("[Você]: ", end="")
        except:
            print("\n[Erro] Conexão perdida.")
            break

def iniciar_cliente():
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    
    # IMPORTANTE: Substitua pelo IP do computador do seu amigo
    ip_servidor = input("Digite o IP do Servidor: ")
    
    try:
        client.connect((ip_servidor, 5555))
        print("[Conectado] Você entrou no chat!")
    except Exception as e:
        print(f"[Erro] Não foi possível conectar: {e}")
        return
    
    # Cria uma thread para receber mensagens em segundo plano
    threading.Thread(target=receber_mensagens, args=(client,), daemon=True).start()
    
    # Loop para enviar mensagens
    while True:
        mensagem = input("[Você]: ")
        if mensagem.lower() == 'sair':
            break
        try:
            client.send(mensagem.encode('utf-8'))
        except:
            break

if __name__ == "__main__":
    iniciar_cliente()
