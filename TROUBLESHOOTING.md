# 🏠 Sumário
---
# ⚠️ Resolução de Problemas & Avisos Importantes (Saka Bot)

Este guia centraliza configurações avançadas, comportamentos de hospedagem e soluções rápidas para erros conhecidos.

---

## 📌 Sumário
* [📊 Integração com Google Sheets](#-integração-com-google-sheets)
* [🚀 Hospedagem no Render](#-hospedagem-no-render)
* [🛑 Erros Comuns](#-erros-comuns)
    * [Falha Crítica ao carregar módulo (AttributeError)](#1-attributeerror)
    * [ModuleNotFoundError](#2-modulenotfounderror)
    * [discord.errors.LoginFailure](#3-discorderrorsloginfailure)

---

## 📊 Integração com Google Sheets

> [!CAUTION]
> **SEGURANÇA DE CHAVES:** Nunca envie o arquivo `credenciais.json` para o GitHub. Se o Google detectar uma chave exposta, ela será revogada instantaneamente.

**Como configurar corretamente:**
1. Abra o arquivo `.json` no seu computador.
2. Copie todo o conteúdo (a estrutura de chaves `{...}`).
3. No seu `.env` ou painel da hospedagem, cole o bloco como uma string de linha única:
   * *Exemplo:* `GOOGLE_CREDENTIALS={"type": "service_account", ...}`

[ 🏠 Voltar ao Sumário ](#-sumário)
---

## 🚀 Hospedagem no Render

### 1. Sistemas de Arquivos Efêmeros
O Render limpa o armazenamento local a cada reinicialização ou *deploy*.
* **Regra:** Não use armazenamento local para dados persistentes (logs `.txt` ou `.sqlite`).
* **Solução:** Utilize bancos de dados externos ou a API do Google Sheets.

### 2. Forçar Versão do Python
Se houver incompatibilidade de bibliotecas, force a versão no painel do Render:
1. Vá em **Environment** -> **Add Environment Variable**.
2. **Key:** `PYTHON_VERSION` | **Value:** `3.14.3`

[ 🏠 Voltar ao Sumário ](#-sumário)
---

## 🛑 Erros Comuns

### 1. `AttributeError`
**Mensagem:** `Extension '{modulo}' raised an error: AttributeError: Configuração '{caminho}' não existe.`

* **Causa:** O código tentou acessar uma chave de configuração que não existe no seu arquivo `.env` ou o arquivo de config não foi carregado.
* **Solução:** 
    - Verifique se você renomeou o `.env.example` para `.env`.
    - Confira se a variável mencionada no erro está presente no arquivo.
    - Verifique se o arquivo está no local correto ou se o caminho dentro do código do módulo está de acordo.
    - Reinicie o bot para garantir o carregamento das novas variáveis.

### 2. `ModuleNotFoundError`
* **Causa:** Dependência não instalada no ambiente.
* **Solução:** Execute `pip install -r requirements.txt`. Se estiver usando `venv`, certifique-se de que ele está ativado.

### 3. `discord.errors.LoginFailure`
* **Causa:** Token do bot inválido ou expirado.
* **Solução:** Gere um novo token no [Discord Developer Portal](https://discord.com/developers/applications) e atualize a variável `DISCORD_TOKEN`.

[ 🏠 Voltar ao Sumário ](#-sumário)
---

