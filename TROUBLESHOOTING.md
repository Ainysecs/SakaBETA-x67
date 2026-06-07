---

# ⚠️ Resolução de Problemas & Avisos Importantes
Este guia centraliza configurações avançadas, comportamentos de hospedagem e soluções rápidas para erros conhecidos no desenvolvimento e uso da Saka.

---

## 📌 Sumário

* [📊 Integração com Google Sheets](#-integração-com-google-sheets)
* [🚀 Hospedagem no Render](#-hospedagem-no-render)

* [🛑 Erros Comuns](#-erros-comuns)
   * [1. AttributeError (Configuração inexistente)](#1-attributeerror)
   * [2. ModuleNotFoundError](#2-modulenotfounderror)
   * [3. discord.errors.LoginFailure](#3-discorderrorsloginfailure)
   * [4. Interaction Already Acknowledged](#4-interaction-already-acknowledged)
   * [5. Ignoring Exception in App Commands Tree](#5-ignoring-exception-in-app-commands-tree)
   * [6. discord.errors.Forbidden (403)](#6-discord.errors.Forbidden-(403))
   * [7. Privileged Intents Required](#7-privileged-intents-require)
   * [8. Comandos Slash Não Aparecem no Servidor](#8-comandos-slash-não-aparecem-no-servidor)

* [🛠️ Problemas na Instalação e Ambiente](#-problemas-na-instalação-e-ambiente)

---

## 📊 Integração com Google Sheets
> [!CAUTION]
> **SEGURANÇA DE CHAVES:** Nunca envie o arquivo `credenciais.json` para o GitHub (ou qualquer outro repositório público). Se o Google detectar uma chave exposta, ela será revogada instantaneamente.

**Como configurar corretamente as credenciais:**

1. Abra o arquivo `.json` gerado pelo Google Cloud no seu computador.
2. Copie todo o conteúdo (a estrutura de chaves `{...}`).
3. No seu arquivo `.env` (ou no painel de variáveis da hospedagem), cole o bloco inteiro como uma **string de linha única**:
* *Exemplo:* `GOOGLE_CREDENTIALS={"type": "service_account", "project_id": "saka-bot", ...}`

[ 🏠 Voltar ao Sumário ](#top)

---

## 🚀 Hospedagem no Render
### 1. Sistemas de Arquivos Efêmeros
O Render (assim como Heroku e afins) limpa o armazenamento local do servidor a cada reinicialização ou *deploy*.

* **Regra:** Não utilize o armazenamento local para salvar dados persistentes (como logs em `.txt` ou bancos de dados locais em `.sqlite`).
* **Solução:** Utilize bancos de dados externos (PostgreSQL, MongoDB) ou a integração nativa com a API do Google Sheets.

### 2. Forçar a Versão do Python
Caso enfrente incompatibilidade de bibliotecas devido à versão padrão do Render, você pode forçar a versão correta no painel:

1. Navegue até **Environment** -> **Add Environment Variable**.
2. Adicione a variável:
* **Key:** `PYTHON_VERSION`
* **Value:** `3.14.3`

[ 🏠 Voltar ao Sumário ](#top)

---

## 🛑 Erros Comuns
### 1. `AttributeError`

**Mensagem de Erro:** 

```text
Extension '{modulo}' raised an error: AttributeError: Configuração '{caminho}' não existe.
```

* **Causa:** O código tentou acessar uma chave de configuração que não existe no seu arquivo `.env`, ou o arquivo de ambiente não foi carregado corretamente.
* **Solução:** Verifique se você renomeou o arquivo `config/.env.example` para `.env` e o moveu para a raiz.
  * Confira se a variável exata mencionada no erro está presente e preenchida no arquivo.
  * Reinicie o bot para garantir que as novas variáveis de ambiente sejam carregadas.


### 2. `ModuleNotFoundError`
* **Causa:** Uma dependência necessária para rodar o bot ou o módulo não está instalada no seu ambiente.
* **Solução:** Execute o comando abaixo no terminal. Se estiver usando um ambiente virtual (`venv`), certifique-se de que ele está ativado.

```bash
pip install -r requirements.txt
```

### 3. `discord.errors.LoginFailure`
* **Causa:** O Token do bot é inválido, foi revogado ou expirou.
* **Solução:** Gere um novo token no [Discord Developer Portal](https://discord.com/developers/applications) e atualize o valor da variável `DISCORD_TOKEN` no seu `.env` ou hospedagem.

### 4. `Interaction Already Acknowledged`
**Mensagem de Erro:**

```text
discord.errors.HTTPException: 400 Bad Request (error code: 40060): Interaction has already been acknowledged.
```

* **Causa:** Ocorre quando o bot tenta responder a uma mesma interação (Slash Command, botão ou menu) mais de uma vez usando métodos de resposta inicial (ex: `interaction.response.send_message()`), ou quando tenta responder a uma interação que já foi deferida (`interaction.response.defer()`). A API do Discord permite apenas uma resposta inicial por interação.
* **Solução:**
* **Respostas Subsequentes:** Se precisar enviar mais de uma mensagem no mesmo comando, utilize `interaction.followup.send()` para todas as mensagens após a primeira.
* **Processos Demorados:** Se o comando realizar tarefas que demoram mais de 3 segundos (limite do Discord), use `await interaction.response.defer()` logo no início e conclua com `await interaction.followup.send()`.
* **Revisão de Fluxo:** Verifique se o seu código não possui condicionais (blocos `if/else`) que estejam disparando acidentalmente mais de um `interaction.response` na mesma execução.

### 5. `Ignoring Exception in App Commands Tree`
**Mensagem de Erro:**

```text
[ERROR] discord.app_commands.tree: Ignoring exception in {autocomplete/command} for '{comando}' (Guild: [...], User: [...])
```

* **Causa:** Erro genérico indicando que uma exceção não tratada (bug ou falha lógica) ocorreu durante a execução de um comando ou função de *autocomplete*. O `discord.py` captura a falha para evitar que o bot trave por completo e loga esse aviso (o comando falha silenciosamente para o usuário).
* **Solução:**
* **Analisar o Traceback:** Logo abaixo dessa linha de erro no terminal, haverá um *traceback* (rastreamento). Leia a última linha desse bloco para identificar exatamente qual linha do seu código e qual exceção específica (ex: `KeyError`, `ValueError`) causou a falha.
* **Tratamento Global:** Implemente um manipulador global de erros para a sua *command tree* usando `tree.on_error` para capturar falhas de forma elegante e avisar o usuário que algo deu errado.
* **Tratamento Local:** Utilize o decorador `@app_commands.command.error` na função do comando específico se a falha for algo esperado pelo sistema (como falta de permissões ou argumentos inválidos).

### 6. `discord.errors.Forbidden (403)`
**Mensagem de Erro:**

```text
discord.errors.Forbidden: 403 Forbidden (error code: 50013): Missing Permissions
```

* **Causa:** O bot tentou executar uma ação (como deletar mensagens ou gerir cargos), mas não possui a permissão necessária no servidor ou o cargo do bot está abaixo do cargo do membro que ele está tentando modificar na hierarquia do Discord.
* **Solução:**
* Verifique se o bot possui as permissões corretas (ex: "Gerenciar Mensagens", "Gerenciar Cargos") nas configurações do servidor ou do canal.
* Vá em **Configurações do Servidor > Cargos** e arraste o cargo do **bot** para ficar acima dos cargos que ele precisa gerenciar.

### 7. `Privileged Intents Required`
**Mensagem de Erro:**

```text
discord.errors.PrivilegedIntentsRequired: Shard ID None is requesting privileged intents that have not been explicitly enabled in the developer portal.
```

* **Causa:** O seu código exige "Intents Privilegiados" (como acessar a lista completa de membros ou ler o conteúdo das mensagens), mas eles não foram ativados na página do aplicativo.
* **Solução:** Acesse o [Discord Developer Portal](https://discord.com/developers/applications), selecione a Saka, vá na aba **Bot**, role a página até a seção **Privileged Gateway Intents** e ative as opções necessárias (geralmente `Server Members Intent` e `Message Content Intent`).

### 8. Comandos Slash Não Aparecem no Servidor

* **Causa:** O Discord possui um cache para comandos de aplicação. Quando você cria ou altera um comando globalmente, pode levar até 1 hora para que ele apareça para os usuários.
* **Solução:**
* Utilize o comando de sincronização administrativa (`/sync` ou `!sync` caso tenha configurado como híbrido e restrito ao dono).
* Se estiver apenas testando, sincronize os comandos em uma guilda específica (servidor de testes, localmente) em vez de sincronizar globalmente, pois a sincronização por guilda é instantânea.
* Reinicie o aplicativo do Discord (Ctrl + R).

[ 🏠 Voltar ao Sumário ](#top)

---

## 🛠️ Problemas na Instalação e Ambiente
### 1. Erros ao usar o Docker (Produção)
Se o comando `docker compose up -d --build` falhar:
* **Portas em uso:** Certifique-se de que não há outro serviço rodando nas portas exigidas pelo bot.
* **Cache quebrado:** Tente forçar a reconstrução da imagem sem usar o cache do Docker:
```bash
docker compose build --no-cache
docker compose up -d
```

### 2. Problemas no Ambiente Virtual Local (`venv`)
Se você não está usando Docker e encontrou erros ao iniciar o bot localmente:

* **O comando `source venv/bin/activate` dá erro de sintaxe:**
Isso ocorre se você estiver usando um terminal diferente do Bash/Zsh (como o Fish). Use a extensão correta para o seu shell. Exemplos:
```bash
# Para usuários de Fish Shell:
source venv/bin/activate.fish

# Para usuários de PowerShell (Linux/Mac):
source venv/bin/Activate.ps1
```

[ 🏠 Voltar ao Sumário ](#top)

---
