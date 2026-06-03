import socket
import threading

def receber_mensagens(conn):
    while True:
        try:
            mensagem = conn.recv(1024).decode('utf-8')
            if not mensagem:
                break
            print(f"\n[Amigo]: {mensagem}")
            print("[Você]: ", end="", flush=True)
        except:
            print("\n[Erro] Conexão perdida com o amigo.")
            break

def iniciar_servidor():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    
    server.bind(('0.0.0.0', 5555))
    server.listen(1)
    
    print("[Iniciando] Servidor aberto!")
    print("[Aguardando] Esperando seu amigo se conectar na porta 5555...")
    
    conn, addr = server.accept()
    print(f"\n[Conectado] Amigo conectado pelo IP {addr[0]}! Pode começar a digitar.")
    
    threading.Thread(target=receber_mensagens, args=(conn,), daemon=True).start()
    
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
