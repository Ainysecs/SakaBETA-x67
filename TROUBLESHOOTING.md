```markdown
# ⚠️ Resolução de Problemas & Avisos Importantes (Saka Bot)

Este guia centraliza todas as configurações avançadas, comportamentos específicos de hospedagem e soluções para erros comuns do projeto.

---

## 📊 Integração com Google Sheets

* **Proibido arquivos físicos no repositório:** Por severas questões de segurança das suas chaves de API, **nunca** coloque ou envie o arquivo físico `credenciais.json` para o GitHub. Se o Google detectar uma chave exposta, ela será revogada instantaneamente.
* **Como configurar corretamente:** 1. Abra o arquivo `.json` gerado pelo console do Google Cloud no seu computador.
    2. Copie todo o conteúdo em formato de texto dele (toda a estrutura de chaves `{...}`).
    3. Cole esse bloco inteiro de texto diretamente como uma string de linha única dentro da variável correspondente no seu arquivo `.env` local ou no painel de Environment Variables da sua hospedagem.
       * *Exemplo:* `GOOGLE_CREDENTIALS='{"type": "service_account", "project_id": "..."}'`

---

## 🚀 Hospedagem no Render

### 1. Sistemas de Arquivos Efêmeros
O Render opera em contêineres que limpam o armazenamento interno local toda vez que o serviço é reiniciado, atualizado ou entra em modo de repouso (*sleep*). 
* **Regra de Ouro:** Nunca configure o bot para salvar dados persistentes (como logs em `.txt`, históricos em `.json` ou bancos de dados locais `.sqlite`) no disco local. 
* **Solução:** Toda e qualquer informação que precise sobreviver a reinicializações deve ser enviada e gerenciada via banco de dados externo ou através da API do Google Sheets.

### 2. Forçar Versão do Python (Se necessário)
Por padrão, o Render usará a versão estável nativa do ambiente deles. Caso você note que alguma biblioteca quebrou por incompatibilidade, você pode forçar o Render a usar exatamente a mesma versão do seu ambiente de desenvolvimento.
* **Onde configurar:**
    1. Acesse o painel de controle do seu serviço no **Render**.
    2. No menu lateral esquerdo, clique na aba **Environment**.
    3. Clique no botão **Add Environment Variable**.
    4. No campo **Key**, digite: `PYTHON_VERSION`
    5. No campo **Value**, digite: `3.14.3`
    6. Clique em **Save Changes** no rodapé da página.

---

## 🛑 Erros Comuns

### Erro: `ModuleNotFoundError`
* **Causa:** Alguma dependência do projeto não foi instalada no ambiente correto.
* **Solução:** Certifique-se de que rodou o comando `pip install -r requirements.txt` e verifique se o seu terminal não está isolado fora do seu ambiente virtual (caso utilize `venv`).

### Erro: `discord.errors.LoginFailure`
* **Causa:** O token do seu bot configurado no `.env` está incorreto, expirou ou não possui as permissões necessárias.
* **Solução:** Vá até o *Discord Developer Portal*, gere um novo token para o seu bot e atualize a variável `DISCORD_TOKEN` no seu `.env`.