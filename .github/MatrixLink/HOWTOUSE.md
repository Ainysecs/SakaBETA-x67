# 🌐 Guia de Configuração de Rede (Chat Terminal)
  Para usar o chat, você e seu amigo precisam estar na mesma rede local (conectados no mesmo Wi-Fi ou roteador). Siga os passos abaixo para descobrir qual IP colocar no programa.

---

## 📋 Pré-requisitos
* Ter o **Python 3** instalado em ambas as máquinas.
* **Nenhuma instalação extra é necessária!** O projeto usa apenas bibliotecas nativas do Python (`socket` e `threading`).

---

## 1. Descobrindo seu IP (No Terminal)
  Abra o terminal do seu sistema operacional e rode o comando correspondente:

### 🐧 No Linux / 🍏 No macOS (`ifconfig` ou `ip a`)
```bash
ifconfig
```
```bash
ip a
```
  Procure pela sua interface de rede activa (geralmente começa com `en`, `eth` ou `wlan`). O resultado será parecido com este:
```text
===========> [EXEMPLO LINUX/MACOS] <===========

enp2s0f1: flags=4163<UP,BROADCAST,RUNNING,MULTICAST>  mtu 1500
    *** inet xx.xx.xx.xx *** netmask 255.255.255.0  broadcast 192.168.1.255
        inet6 fe80::aaaa:bbbb:cccc:dddd  prefixlen 64  scopeid 0x20<link>
        ether aa:bb:cc:dd:ee:ff  txqueuelen 1000  (Ethernet)

lo: flags=73<UP,LOOPBACK,RUNNING>  mtu 65536
        inet 127.0.0.1  netmask 255.0.0.0
```

####🪟 No Windows (ipconfig)
  Procure por "Adaptador Rede Sem Fio Wi-Fi" ou "Adaptador Ethernet":
```text
===========> [EXEMPLO WINDOWS] <===========

Adaptador de Rede Sem Fio Wi-Fi:
   Sufixo DNS específico de conexão. . . . . . . :
   *** Endereço IPv4. . . . . . . . . . . . . . . : xx.xx.xx.xx ***
   Máscara de Sub-rede . . . . . . . . . . . . . : 255.255.255.0
   Gateway Padrão. . . . . . . . . . . . . . . . : 192.168.1.1
```

💡 Nota: O valor que aparecer no lugar de xx.xx.xx.xx (ex: 192.168.1.50) é o seu IP local. Ignore o IP 127.0.0.1 (loopback), ele só serve para o seu próprio computador.

2. Como iniciar o Chat (S.E.T.U.P.)
   Para a comunicação funcionar, um computador deve agir como o Servidor (quem abre a sala) e o outro como o Cliente (quem entra na sala).

#####🏠 Testando sozinho (Na mesma máquina)
```text
   * Abra um terminal e execute: python server.py
   * Abra outro terminal e execute: python client.py
   * Quando o cliente pedir o IP, digite: 127.0.0.1
```

👥 Conversando com um Amigo (Na mesma rede)
```text
===========================================================
  [PASSO 1: O HOSPEDEIRO]      |  [PASSO 2: O CONVIDADO]
===========================================================
  Quem vai abrir o servidor:   |  Quem vai se conectar:
                               |
  1. Roda: python server.py    |  1. Roda: python client.py
  2. Pega o seu IP local       |  2. Digita o IP do amigo
  3. Passa o IP para o amigo   |     quando o terminal pedir
```

#⚠️ Resolução de Problemas (Se não conectar)
    Firewall: O Firewall do Windows ou Linux pode bloquear a porta 5555. Se der erro de conexão, tente desativar temporariamente o firewall ou permitir o Python nas conexões de entrada.
    Redes Isoladas: Algumas redes Wi-Fi públicas ou corporativas (como de universidades) bloqueiam a comunicação direta entre computadores. O chat funciona melhor em redes domésticas.
