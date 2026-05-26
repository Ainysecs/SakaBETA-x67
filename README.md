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
*Painel de controle técnico para gerir o núcleo do bot. Permite atualizar configurações em tempo real e monitorar o desempenho dos módulos.*

| Comando | Descrição | Modo |
| :---: | :--- | :---: |
| `/sync` | Sincronização e limpeza do cache. | `⚡ Hybrid` |
| `/reload` | Recarrega módulos (Cogs). | `⚡ Hybrid` |
| `/cogs` | Monitoramento dos módulos. | `⚡ Hybrid` |
| `/stats` | Performance e uptime. | `⚡ Hybrid` |

### 🛡️ Moderação (Servidor)
*Ferramentas essenciais para a staff manter a comunidade limpa, organizada e segura, agilizando as tarefas diárias de moderação.*

| Comando | Descrição | Modo |
| :---: | :--- | :---: |
| `/clear` | Limpeza de histórico. | `Slash Only` |
| `/member` | Gestão de membros. | `Slash Only` |

### 🧩 Extras & Utilidades
*Sistemas auxiliares, integrações de APIs externas e painéis interativos criados para facilitar o suporte e o dia a dia dos membros.*

| Comando | Descrição | Modo |
| :---: | :--- | :---: |
| `/help` | Lista de comandos. | `⚡ Hybrid` |
| `/support` | Canal de atendimento (SAC). | `Slash Only` |
| `/btcmd` | Brawl Tools. | `Slash Only` |
| `/gcmd` | Comandos gerais. | `Slash Only` |

### 🌐 Área Pública (Comunitários)
*Recursos interativos e de entretenimento focados no utilizador final.*

| Comando | Descrição | Modo |
| :---: | :--- | :---: |
| `/ai` | Interação com IA (texto/imagem). | `Slash Only` |

---

> ℹ️ **Nota de Compatibilidade:** 
> - Comandos marcados com `⚡ Hybrid` aceitam prefixo `!` e `slash (/)`. 
> - Comandos marcados como `Slash Only` funcionam **exclusivamente** através de `slash (/)`.

---

## 🛠️ Como Instalar

> ℹ️ **Pré-requisito:** Recomenda-se o uso do **Python 3.14.x** para garantir a compatibilidade com todas as dependências.

1. Clone o repositório:
```bash
   git clone [https://github.com/Ainysecs/SakaBOT.git](https://github.com/Ainysecs/SakaBOT.git)
```

2. Instale as dependências:
```bash
   pip install -r requirements.txt
```

3. Configure as credenciais (.env): 
   Crie uma cópia do arquivo .env.example (localizado dentro da pasta config), remova o .example do nome e mova-o para a raiz do projeto.

Se preferir fazer isso rapidamente pelo terminal, execute:
```bash
cp config/.env.example .env
```

4. Inicie o bot:
```bash
   python3 saka.py
```

---

## ⚠️ Avisos Importantes & Dicas

### 📊 Integração com Google Sheets
*   **Sem arquivos físicos:** Por questões de segurança (especialmente no Render), **não** envie o arquivo `credenciais.json` para o repositório. 
*   **Como configurar:** Abra o JSON gerado pelo Google, copie todo o seu conteúdo e cole-o diretamente como uma string dentro da variável correspondente no seu arquivo `.env` (ou no painel de Environment Variables do Render).

### 🚀 Hospedagem no Render
*   **Sistemas Efêmeros:** O Render apaga arquivos locais temporários a cada reinicialização. Por isso, toda e qualquer configuração ou dado persistente deve ser salvo no Google Sheets (ou em variáveis de ambiente), nunca em arquivos locais como `.txt` ou `.json`.
* **Versão do Python (Apenas no Render):** Caso julgue necessário forçar a versão na hospedagem, defina a Environment Variable `PYTHON_VERSION` como `3.14.3` na aba **Environment** do painel do Render. Localmente, o projeto rodará com a versão do Python instalada na sua máquina.

---

### 📝 Contribuição

Sinta-se à vontade para abrir uma Issue ou enviar um Pull Request para melhorias!

