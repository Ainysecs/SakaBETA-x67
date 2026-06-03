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
   * No Prompt de Comando (cmd) ou PowerShell, digite:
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

## 2. Como iniciar o Chat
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













































