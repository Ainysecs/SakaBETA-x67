# 🤖 Saka Bot

A **Saka** é um bot para Discord focado em automação, gestão de servidores e ferramentas úteis para a comunidade.

---

## ⚙️ Status do Ambiente
*   **Hospedagem:** Render
*   **Versão do Python:** 3.14.3
*   **Status:** Online

---

## 🚀 Comandos da Saka

### ⚙️ Administração (Sistema)
*Estes comandos possuem suporte híbrido: funcionam com **Slash Commands (/ )** e **Prefixo (!)**.*

| Comando | Descrição | Modo |
| :---: | :--- | :---: |
| `/sync` | Sincronização e limpeza do cache. | `⚡ Hybrid` |
| `/reload` | Recarrega módulos (Cogs). | `⚡ Hybrid` |
| `/cogs` | Monitoramento dos módulos. | `⚡ Hybrid` |
| `/stats` | Performance e uptime. | `⚡ Hybrid` |

### 🛡️ Moderação (Servidor)
*Comandos de uso exclusivo via **Slash Commands (/)**.*

| Comando | Descrição | Modo |
| :---: | :--- | :---: |
| `/clear` | Limpeza de histórico. | `Slash Only` |
| `/member` | Gestão de membros. | `Slash Only` |

### 🧩 Extras & Utilidades
*Comandos de uso exclusivo via **Slash Commands (/)**.*

| Comando | Descrição | Modo |
| :---: | :--- | :---: |
| `/help` | Lista de comandos. | `⚡ Hybrid` |
| `/support` | Canal de atendimento (SAC). | `Slash Only` |
| `/nerdscmd` | Mural dos Nerds. | `Slash Only` |
| `/btcmd` | Brawl Tools. | `Slash Only` |
| `/gcmd` | Comandos gerais. | `Slash Only` |

### 🌐 Área Pública (Comunitários)
*Comandos de uso exclusivo via **Slash Commands (/)**.*

| Comando | Descrição | Modo |
| :---: | :--- | :---: |
| `/ai` | Interação com IA (texto/imagem). | `Slash Only` |

---

> ℹ️ **Nota de Compatibilidade:** 
> - Comandos marcados com `⚡ Hybrid` aceitam prefixo `!` e `slash (/)`. 
> - Comandos marcados como `Slash Only` funcionam **exclusivamente** através de `slash (/)`.

---

## 🛠️ Como Instalar
Caso queira executar este projeto localmente:

1. Clone o repositório:
```bash
   git clone [https://github.com/Ainysecs/SakaBOT.git](https://github.com/Ainysecs/SakaBOT.git)
```

2. Instale as dependências:
```bash
   pip install -r requirements.txt
```

3. Configure seu arquivo .env com as credenciais. Crie uma cópia do '.env.example' (localizado na pasta config),apague o '.example' e coloque na raíz do projeto.

4. Inicie o bot:
```bash
   python3 main.py
```

### 📝 Contribuição
Sinta-se à vontade para abrir uma Issue ou enviar um Pull Request para melhorias!

