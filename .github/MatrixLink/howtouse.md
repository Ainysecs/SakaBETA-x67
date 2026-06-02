# 🌐 Guia de Configuração de Rede (Chat Terminal)
  Para usar o chat, você e seu amigo precisam estar na mesma rede local. Siga os passos abaixo para descobrir qual IP colocar no programa.

## 1. Descobrindo seu IP (No Terminal)
  Rode o comando `ifconfig` (ou `ip a` no Linux / `ipconfig` no Windows) no terminal. O resultado será parecido com o exemplo abaixo:

```text
===========> [EXEMPLO] <===========

enp2s0f1: flags=4163<UP,BROADCAST,RUNNING,MULTICAST>  mtu 1500
    *** inet xx.xx.xx.xx *** netmask 255.255.255.0  broadcast 192.168.1.255
        inet6 fe80::aaaa:bbbb:cccc:dddd  prefixlen 64  scopeid 0x20<link>
        ether aa:bb:cc:dd:ee:ff  txqueuelen 1000  (Ethernet)
        RX packets 223626  bytes 276529404 (276.5 MB)
        RX errors 0  dropped 40  overruns 0  frame 0
        TX packets 49993  bytes 12795037 (12.7 MB)
        TX errors 0  dropped 0 overruns 0  carrier 0  collisions 0

lo: flags=73<UP,LOOPBACK,RUNNING>  mtu 65536
        inet 127.0.0.1  netmask 255.0.0.0
        inet6 ::1  prefixlen 128  scopeid 0x10<host>
        loop  txqueuelen 1000  (Loopback Local)
```

## 2. Como iniciar o Chat (S.E.T.U.P.)
  Para a comunicação funcionar, um computador deve agir como o **Servidor** (quem aguarda a chamada) e o outro como o **Cliente** (quem disca).

Siga o fluxo abaixo dependendo do seu objetivo:

### 🏠 Testando sozinho (Na mesma máquina)
1. Abra um terminal e execute: `python server.py`
2. Abra outro terminal e execute: `python client.py`
3. Quando o cliente pedir o IP, digite: `127.0.0.1`

---

### 👥 Conversando com um Amigo (Na mesma rede)

```text
===========================================================
  [PASSO 1: O HOSPEDEIRO]      |  [PASSO 2: O CONVIDADO]
===========================================================
  Quem vai abrir o servidor:   |  Quem vai se conectar:
                               |
  1. Roda: python server.py    |  1. Roda: python client.py
  2. Pega o seu IP {inet}      |  2. Digita o IP do amigo
  3. Passa o IP para o amigo   |     quando o terminal pedir
```
