import socket
import threading

CHAVE_SECRETA = "minha_chave_de_emergencia_123"

def criptografar_descriptografar(texto, chave):
    return "".join(chr(ord(c) ^ ord(chave[i % len(chave)])) for i, c in enumerate(texto))

def receber_mensagens(client_socket):
    while True:
        try:
            mensagem_criptografada = client_socket.recv(1024).decode('utf-8')
            if not mensagem_criptografada:
                break
            
            mensagem_limpa = criptografar_descriptografar(mensagem_criptografada, CHAVE_SECRETA)
            
            print(f"\n[Mensagem]: {mensagem_limpa}")
            print("[Você]: ", end="", flush=True)
            
        except Exception:
            print("\n[Erro] Conexão perdida ou encerrada.")
            break

def iniciar_cliente():
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    
    ip_servidor = input("Digite o IP do Servidor: ")
    porta = input("Digite a Porta (ex: 5555): ")
    
    try:
        client.connect((ip_servidor, int(porta)))
        print("[Conectado] Você entrou no chat! Digite 'sair' para desconectar.")
    except Exception as e:
        print(f"[Erro] Não foi possível conectar: {e}")
        return
    
    threading.Thread(target=receber_mensagens, args=(client,), daemon=True).start()
    
    while True:
        mensagem = input("[Você]: ")
        
        if mensagem.lower() == 'sair':
            client.close()
            break
            
        if mensagem.strip() != "":
            try:
                mensagem_segura = criptografar_descriptografar(mensagem, CHAVE_SECRETA)
                client.send(mensagem_segura.encode('utf-8'))
            except Exception:
                print("\n[Erro] Falha ao enviar mensagem.")
                break

if __name__ == "__main__":
    iniciar_cliente()
