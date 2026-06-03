import socket
import threading

def receber_mensagens(conn):
    while True:
        try:
            mensagem = conn.recv(1024).decode('utf-8')
            if not mensagem:
                break
            print(f"\n[Amigo]: {mensagem}")
            # Reimprime o seu próprio cursor de digitação para não quebrar o visual
            print("[Você]: ", end="", flush=True)
        except:
            print("\n[Erro] Conexão perdida com o amigo.")
            break

def iniciar_servidor():
    # Cria o socket
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    
    # Faz o bind no IP local (0.0.0.0 permite conexões da rede) e na mesma porta do cliente
    server.bind(('0.0.0.0', 5555))
    server.listen(1)
    
    print("[Iniciando] Servidor aberto!")
    print("[Aguardando] Esperando seu amigo se conectar na porta 5555...")
    
    # Trava o código aqui até que o client.py se conecte
    conn, addr = server.accept()
    print(f"\n[Conectado] Amigo conectado pelo IP {addr[0]}! Pode começar a digitar.")
    
    # Cria uma thread para receber mensagens em segundo plano
    threading.Thread(target=receber_mensagens, args=(conn,), daemon=True).start()
    
    # Loop para enviar mensagens
    while True:
        mensagem = input("[Você]: ")
        if mensagem.lower() == 'sair':
            print("Encerrando o chat...")
            break
        try:
            conn.send(mensagem.encode('utf-8'))
        except:
            print("\n[Erro] Não foi possível enviar a mensagem.")
            break
            
    conn.close()
    server.close()

if __name__ == "__main__":
    iniciar_servidor()
