---
# 🤖 Saka Bot
A **Saka** é um bot para Discord focado em automação, gestão de servidores e ferramentas úteis para a comunidade.

---

## ⚙️ Ambiente e Tecnologias
* **Hospedagem:** Render
* **Keep-Alive (Ping):** Cron-Job
* **Linguagem:** Python 3.14.3

---

## 🚀 Comandos da Saka
> ℹ️ **Legenda de Compatibilidade:**
> * `⚡ Híbrido`: Aceita tanto o prefixo padrão (ex: `!`) quanto comandos `slash (/)`.
> * `Apenas Slash`: Funciona **exclusivamente** através de `slash (/)`.
> 
> 

### ⚙️ Administração (Sistema)
*Painel de controle técnico para gerir o núcleo do bot. Permite atualizar configurações em tempo real e monitorar o desempenho dos módulos.*

| Comando | Descrição | Modo |
| --- | --- | --- |
| `/sync` | Sincronização da árvore de comandos e limpeza do cache. | `⚡ Híbrido` |
| `/reload` | Recarrega módulos (Cogs) sem reiniciar o bot. | `⚡ Híbrido` |
| `/cogs` | Monitoramento e gestão dos módulos ativos. | `⚡ Híbrido` |
| `/stats` | Exibe dados de performance, latência e uptime. | `⚡ Híbrido` |

### 🛡️ Moderação (Servidor)
*Ferramentas essenciais para a staff manter a comunidade limpa, organizada e segura.*

| Comando | Descrição | Modo |
| --- | --- | --- |
| `/clear` | Limpeza de histórico e mensagens em massa. | `Apenas Slash` |
| `/member` | Gestão estética de membros usando Google Sheets. | `Apenas Slash` |

### 🧩 Extras & Utilidades
*Sistemas auxiliares e painéis interativos criados para facilitar o suporte e o dia a dia do servidor.*

| Comando | Descrição | Modo |
| --- | --- | --- |
| `/help` | Lista dinâmica e interativa de comandos. | `⚡ Híbrido` |
| `/support` | Criação da mensagem de "Suporte" (piada). | `Apenas Slash` |
| `/gcmd` | Comandos gerais e painel de utilidades fixo. | `Apenas Slash` |

### 🌐 Área Pública (Comunidade)
*Recursos interativos e de entretenimento focados na experiência do utilizador final.*

| Comando | Descrição | Modo |
| --- | --- | --- |
| `/ai` | Interação com a IA do bot. | `⚡ Híbrido` |
| `/deals` | Interação com a API do ITAD (Game Tracker). | `⚡ Híbrido` |


---

## 🛠️ Instalação e Execução
> 💅 **Nota de Arquitetura:** A partir da versão `v3.0`, a arquitetura da Saka foi completamente conteinerizada. O uso do **Docker** é o padrão recomendado para garantir a máxima performance (`uvloop` nativo) e isolamento perfeito do sistema.

### Passo 1: Preparação do Ambiente
1. Clone o repositório para a sua máquina:

```bash
git clone https://github.com/Ainysecs/SakaBOT.git
cd SakaBOT
```

2. Configure as credenciais de ambiente (`.env`):
Crie uma cópia do arquivo `.env.example` (localizado na pasta `config`), remova a extensão `.example` e mova-o para a raiz do projeto. Via terminal:

```bash
cp config/.env.example .env
```

### Passo 2: Execução via Docker (Produção / Recomendado)
Certifique-se de ter o Docker e o Docker Compose instalados. Na raiz do projeto, execute:

```bash
docker compose up -d --build
```

*O contêiner irá construir a imagem otimizada. Caso detecte o ambiente de produção (ex: Render), o servidor de persistência (keep-alive) será ativado automaticamente.*

### Alternativa: Execução Local (Desenvolvimento)
Caso deseje rodar a aplicação localmente para testar módulos sem utilizar o Docker (Requer **Python 3.14+**):

1. Crie e ative um ambiente virtual (`venv`) para isolar as dependências:
```bash
# Criação do ambiente
python -m venv venv

# Ativação no Windows:
venv\Scripts\activate

# Ativação no Linux/macOS:
source venv/bin/activate
```

2. Com o ambiente ativado, instale as dependências:
```bash
pip install -r requirements.txt
```

3. Inicie o bot:
```bash
python saka.py
```

> *Nota: O recurso de otimização de performance (`uvloop`) não possui suporte nativo no Windows e será ignorado caso esteja testando neste Sistema Operacional.*

---

## ❓ Resolução de Problemas

Se encontrar dificuldades ao configurar as integrações (como o Google Sheets), variáveis de ambiente ou deploy na hospedagem, consulte o [Guia de Resolução de Problemas](TROUBLESHOOTING.md) para obter instruções detalhadas.

## 📝 Como Contribuir

Encontrou um bug ou tem uma ideia nova? Sinta-se à vontade para abrir uma **Issue** ou enviar um **Pull Request**. Toda ajuda é bem-vinda para melhorar a Saka!

---
