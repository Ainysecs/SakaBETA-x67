import socket
import threading

CHAVE_SECRETA = "minha_chave_de_emergencia_123"

clientes_conectados = []

def criptografar_descriptografar(texto, chave):
    """Função XOR (mesma do cliente) para lermos os logs no servidor"""
    return "".join(chr(ord(c) ^ ord(chave[i % len(chave)])) for i, c in enumerate(texto))

def transmitir_mensagem(mensagem_criptografada, remetente):
    """Repassa a mensagem criptografada para todos, exceto quem enviou"""
    for cliente in clientes_conectados:
        if cliente != remetente:
            try:
                cliente.send(mensagem_criptografada.encode('utf-8'))
            except:
                cliente.close()
                if cliente in clientes_conectados:
                    clientes_conectados.remove(cliente)

def gerenciar_cliente(conn, addr):
    """Função que roda em paralelo para CADA cliente conectado"""
    print(f"\n[Nova Conexão] {addr} entrou no chat.")
    clientes_conectados.append(conn)
    
    while True:
        try:
            mensagem_criptografada = conn.recv(1024).decode('utf-8')
            if not mensagem_criptografada:
                break
        
            mensagem_limpa = criptografar_descriptografar(mensagem_criptografada, CHAVE_SECRETA)
            print(f"[{addr[0]}] disse: {mensagem_limpa}")
            
            transmitir_mensagem(mensagem_criptografada, conn)
            
        except:
            break
            
    print(f"\n[Desconectado] {addr} saiu do chat.")
    if conn in clientes_conectados:
        clientes_conectados.remove(conn)
    conn.close()

def iniciar_servidor():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    
    server.bind(('0.0.0.0', 5555))
    
    server.listen() 
    
    print("[Iniciando] Servidor HUB de Emergência aberto na porta 5555!")
    print("[Aguardando] Esperando conexões (suporta múltiplos clientes)...")
    
    while True:
        conn, addr = server.accept()
        threading.Thread(target=gerenciar_cliente, args=(conn, addr), daemon=True).start()

if __name__ == "__main__":
    iniciar_servidor()
