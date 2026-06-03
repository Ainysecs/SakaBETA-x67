# 🌐 Guia de Configuração de Rede (Chat Terminal)
Para usar o chat, você e seu amigo precisam estar na mesma rede local (conectados no mesmo Wi-Fi ou roteador). Siga os passos abaixo para configurar e rodar o sistema.

---

## 📋 Pré-requisitos
* Ter o **Python 3** instalado em ambas as máquinas.
* **Nenhuma instalação extra é necessária!** O projeto usa apenas as bibliotecas nativas `socket` e `threading`.

---

## 1. Descobrindo seu IP Local
Abra o terminal do seu sistema operacional e execute o comando correspondente para descobrir o seu endereço de IP:

### 🪟 Windows
No Prompt de Comando (cmd) ou PowerShell, digite:
```bash
ipconfig
```

Procure por "Adaptador Rede Sem Fio Wi-Fi" ou "Adaptador Ethernet" e localize a linha:
* Endereço IPv4. . . . . . . . . . . . . . . : 192.168.1.X

### 🐧 Linux / 🍏 macOS
No terminal, digite:
```bash
ip a
```

(Se não funcionar, tente ifconfig). Procure pela sua interface ativa (geralmente começa com en, eth ou wlan). O resultado será parecido com este:
```plaintext
enp2s0f1: flags=4163<UP,BROADCAST,RUNNING,MULTICAST>  mtu 1500
        inet 192.168.1.50  netmask 255.255.255.0  broadcast 192.168.1.255
```
💡 Nota: O seu IP local será algo como 192.168.X.X ou 10.0.X.X.
    ⚠️ Atenção: Ignore o IP 127.0.0.1 (loopback), ele só serve para testes no seu próprio computador.

## 2. Guia de Tunelamento de Rede usando o Ngrok (opcional)
   * Quando você executa o Matrix-Link Central Hub (server.py), ele fica rodando estritamente na sua máquina local. Por padrão, dispositivos fora da sua rede Wi-Fi ou cabo local não conseguem enxergar ou se conectar a ele devido às barreiras do Firewall e do NAT do seu roteador.

   * Para burlar isso sem precisar mexer em configurações arriscadas de abertura de portas no roteador, usamos o Ngrok. O Ngrok cria um túnel público e seguro direto para a porta local do servidor.

👤 Parte 1: Para o Host (A pessoa que vai rodar o Servidor)
   * Se você é quem vai hospedar a sala de chat, siga estes passos para tornar seu servidor acessível de qualquer lugar do mundo:
Passo 1: Instalar o Ngrok
    Acesse ngrok.com, crie uma conta gratuita e faça o download da versão correspondente ao seu Sistema Operacional (Windows, macOS ou Linux).
    Extraia o arquivo .zip baixado em uma pasta de sua preferência.

Passo 2: Autenticar seu Agente
   * Antes de abrir canais, você precisa vincular o programa à sua conta usando seu token de autenticação pessoal (você só precisa fazer isso uma única vez).
   * Copie o seu Auth Token no painel principal do site do Ngrok.
   * Abra o terminal/prompt de comando na pasta onde você extraiu o Ngrok e execute:
```bash
ngrok config add-authtoken SEU_TOKEN_DE_AUTENTICACAO_AQUI
```

Passo 3: Iniciar o Matrix Central Hub
Primeiro, execute o script do servidor para que exista uma porta local ativa escutando conexões:
```bash
python3 matrix-server.py
```

Você verá a mensagem: 🌐 MATRIX-LINK CENTRAL HUB RUNNING ON PORT 5555.
Passo 4: Ativar o Túnel do Ngrok

Abra uma nova janela de terminal separada (mantenha o terminal do servidor rodando em segundo plano) e diga ao Ngrok para redirecionar o tráfego TCP para a porta do seu servidor:
Bash

ngrok tcp 5555

Passo 5: Extrair o Link Público

O Ngrok vai limpar a tela do terminal e exibir o status da conexão. Olhe atentamente para a linha Forwarding:
Plaintext

Session Status                online
Account                       Seu Nome (User_ID)
Version                       3.x.x
Region                        United States (us)
Latency                       45ms
Web Interface                 http://127.0.0.1:4040
Forwarding                    tcp://0.tcp.ngrok.io:12345 -> localhost:5555

    O Endereço de Ouro: Identifique o texto que começa com tcp://.

        Exemplo da imagem: 0.tcp.ngrok.io:12345

    Ação: Copie apenas o trecho após o tcp:// (neste caso, 0.tcp.ngrok.io:12345) e envie para os seus amigos.
    
    ⚠️ AVISO CRÍTICO: Sempre que você fechar e reabrir o Ngrok na conta gratuita, os números da porta no final do link (ex: :12345) mudam. Você precisará enviar o novo link atualizado para os clientes caso reinicie o túnel.

👥 Parte 2: Para os Clientes (As pessoas que vão entrar no chat)

Se outra pessoa está hospedando o servidor e te passou o link do Ngrok, o seu processo é extremamente simples. Você não precisa instalar o Ngrok.
Passo 1: Executar o Cliente

Abra o seu terminal na pasta do arquivo e execute o cliente Matrix-Link:
```bash
python matrix_client.py
```

Passo 2: Inserir as Credenciais
    Terminal ID (Username): Digite o seu apelido de preferência.
    Host IP/Link: Cole o endereço exato que o host te enviou.
        Exemplo de Entrada: 0.tcp.ngrok.io:12345
        (O script do cliente foi programado para quebrar esse texto automaticamente, separando o link da porta sozinho).
    Encryption Key: Digite a senha secreta combinada estritamente com o seu grupo.

Passo 3: Conectar

Pressione Enter. A tela será limpa e você entrará na rede oculta e criptografada.
🛠️ Resolução de Problemas (Troubleshooting)
    Erro: Connection Refused ou Server Offline
        Causa: O host esqueceu de ligar o server.py antes de abrir o Ngrok, ou o link do Ngrok expirou/mudou após reiniciar.
        Solução: O host deve verificar se o servidor está ativo, reiniciar o Ngrok e conferir se os números no final do link batem com o que o cliente tentou colar.
        As mensagens aparecem como códigos malucos (🔐 [Encrypted Message - Unreadable...])
        Causa: Você se conectou com sucesso ao servidor, mas a sua Encryption Key (senha da sala) é diferente da senha de quem enviou a mensagem.
        Solução: Use o comando /quit para sair, abra o cliente novamente e certifique-se de que todo mundo digite exatamente a mesma senha, respeitando maiúsculas e minúsculas.

## 3. Como iniciar o Chat
   * Para a comunicação funcionar, um computador deve agir como o Servidor (quem abre a sala) e o outro como o Cliente (quem entra na sala).

### 🏠 Testando sozinho (Na mesma máquina)
   * Abra um terminal e execute: python server.py
   * Abra outro terminal e execute: python client.py
   * Quando o cliente pedir o IP, digite: 127.0.0.1

### 👥 Conversando com um Amigo (Na mesma rede)
```
===========================================================
  [PASSO 1: O HOSPEDEIRO]      |  [PASSO 2: O CONVIDADO]
===========================================================
  Quem vai abrir o servidor:   |  Quem vai se conectar:
                               |
  1. Roda: python server.py    |  1. Roda: python client.py
  2. Descobre seu IP local     |  2. Digita o IP do amigo
  3. Passa o IP para o amigo   |     quando o terminal pedir
```
### ⚠️ Resolução de Problemas (Se não conectar)
   * Firewall: O Firewall do Windows ou Linux pode bloquear a porta padrão do chat (Porta 5555). Se der erro de conexão, tente permitir o Python nas conexões de entrada ou desativar temporariamente o firewall.
   * Redes Isoladas: Algumas redes Wi-Fi públicas, hoteleiras ou corporativas (como de universidades) possuem "Isolamento de AP", o que bloqueia a comunicação direta entre computadores. O chat funciona melhor em redes domésticas.
