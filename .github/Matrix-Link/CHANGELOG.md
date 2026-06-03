# Changelog - Matrix-Link Sub-Project

Toda a documentação oficial de mudanças do ecossistema de comunicação privada de emergência **Matrix-Link**, operando em isolamento total dentro da infraestrutura oculta do repositório principal.

---

## [1.0] - 2026-06-03

### 🌐 Visão Geral da Release
Esta versão marca a obsolescência completa do módulo legível de emergência (Legacy Single-Thread/Raw XOR) e estabelece a **v1.0.0** como o padrão estável de comunicação. O paradigma mudou de um *Broadcast Cego* para um *Relay de Metadados Inteligente*, implementando isolamento por salas virtuais, comandos avançados de sobrevivência no terminal e uma nova identidade visual.

---

### 🚀 Adicionado
- **Roteamento Baseado em Metadados:** O servidor agora opera de forma *Metadata-Aware*. Ele consegue ler a "casca" estrutural de pacotes JSON para mapear dinamicamente usuários e salas sem comprometer a criptografia do conteúdo da mensagem.
- **Isolamento de Salas (RoomID):** Capacidade de segmentar as conexões em canais virtuais independentes. O tráfego de uma sala é completamente invisível para as outras direto na camada de roteamento do servidor.
- **Sistema de Target (Administração Tática):** Comandos `/kick` e `/ban` no servidor atualizados para suportar múltiplos alvos cirúrgicos (Ex: `user:Nome`, `sala:Nome`, `ip:Endereço`).
- **Radar de Clones (Defesa Autônoma):** O cliente agora detecta passivamente se um novo nó tentou clonar seu `Username` na mesma sala e executa uma auto-renomeação randômica defensiva em background.
- **Suite de Comandos de Sobrevivência (Client CLI):** Adição de `/info`, `/clear`, `/history`, `/panic` (ejeção rápida com disfarce chkdsk) e `/quit`.

### 🎨 Modificado
- **Identidade Visual (Upgrade ANSI 256-bits):** Substituição do padrão ANSI clássico por 256 cores. `Color.FRIEND` atualizado para *Deep Cyan Blue* e `Color.SYS` para *Amarelo Ouro Vibrante*.
- **Estrutura de Rede:** Transição de pacotes de strings brutas para payloads estruturados em blocos JSON delimitados por quebra de linha (`\n`), prevenindo *packet sticking*.

### 🛡️ Segurança & Blindagem
- **Criptografia nas Pontas:** Mensagem e assinatura de integridade processadas localmente. O servidor trafega o JSON cegamente.
- **Gerenciamento de Lista Negra Dinâmica:** Validação instantânea no primeiro pacote de metadados recebido, dropando conexões banidas instantaneamente com o pacote `{"cmd": "kick"}`.

### 🗑️ Removido
- **Legacy Client/Server Core:** Removida a lógica antiga de strings concatenadas e broadcast cego absoluto sem suporte a salas.

---

## 🏛️ Arquivo Histórico (Legacy Code - v0.1.0)

<details>
<summary><strong>Expandir: matrix-client-legacy.py</strong></summary>

```python
import socket
import threading

def criptografar_descriptografar(texto, chave):
    return "".join(chr(ord(c) ^ ord(chave[i % len(chave)])) for i, c in enumerate(texto))

def receber_mensagens(client_socket, chave_secreta):
    while True:
        try:
            mensagem_criptografada = client_socket.recv(1024).decode('utf-8')
            if not mensagem_criptografada:
                break
            mensagem_limpa = criptografar_descriptografar(mensagem_criptografada, chave_secreta)
            print(f"\n{mensagem_limpa}")
            print("[Você]: ", end="", flush=True)
        except Exception:
            print("\n[Erro] Conexão perdida com o servidor.")
            break

def iniciar_cliente():
    print("-" * 40)
    print(" TERMINAL SECRETO - MÓDULO DE EMERGÊNCIA ")
    print("-" * 40)

    ip_servidor = input("🌐 IP do Servidor [Enter para 127.0.0.1]: ").strip() or "127.0.0.1"

    porta = 0
    while True:
        entrada_porta = input("🚪 Porta [Enter para 5555]: ").strip()
        if not entrada_porta:
            porta = 5555
            break
        elif entrada_porta.isdigit():
            porta = int(entrada_porta)
            break
        else:
            print("[Aviso] A porta precisa ser um número válido! Tente novamente.")

    nome = ""
    while not nome.strip():
        nome = input("👤 Seu Apelido: ").strip()

    chave_secreta = ""
    while len(chave_secreta) < 8:
        chave_secreta = input("🔑 Chave de Acesso (Mínimo 8 caracteres): ").strip()

    print("-" * 40)
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    try:
        client.connect((ip_servidor, porta))
        print(f"\n[Conectado no IP {ip_servidor}:{porta}]")
        print(f"Bem-vindo, {nome}! (Digite 'sair' para desconectar)")
    except Exception as e:
        print(f"\n[Erro] Não foi possível conectar: {e}")
        return

    threading.Thread(target=receber_mensagens, args=(client, chave_secreta), daemon=True).start()

    while True:
        mensagem = input("[Você]: ")
        if mensagem.lower() == 'sair':
            client.close()
            break
        if mensagem.strip() != "":
            try:
                mensagem_formatada = f"[{nome}]: {mensagem}"
                mensagem_segura = criptografar_descriptografar(mensagem_formatada, chave_secreta)
                client.send(mensagem_segura.encode('utf-8'))
            except Exception:
                break

if __name__ == "__main__":
    iniciar_cliente()