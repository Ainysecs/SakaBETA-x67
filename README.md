# 🌸 Saka Bot

[![Python](https://img.shields.io/badge/Python-3.14%2B-red?logo=python)](https://python.org)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?logo=docker)](https://docker.com)
[![Status](https://img.shields.io/badge/Render-Deploy-46E3B7?logo=render)](https://render.com)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE).

A **Saka** é um bot para Discord focado em automação, gestão de servidores e ferramentas úteis para a comunidade. Todos os comandos são via **Slash Commands** (`/`).

---

## 🚀 Funcionalidades Principais

| Comando | Descrição |
|---------|------------|
| `/help` | Menu interativo com todos os comandos disponíveis. |
| `/sync` | Sincroniza a árvore de comandos com o Discord. |
| `/reload` | Recarrega módulos (cogs) sem reiniciar o bot. |
| `/cogs` | Gerencia e monitora módulos ativos. |
| `/stats` | Exibe métricas de desempenho. |

> 📖 **Todos os comandos e categorias** estão documentados no próprio bot – use `/help` no servidor.

---

## ⚙️ Ambiente & Tecnologias

- **Hospedagem:** [Render](https://render.com)
- **Keep‑Alive:** [Cron‑job](https://cron-job.org)
- **Linguagem:** Python 3.14 (com `uvloop` em Linux/Docker)
- **Contêiner:** Docker / Docker Compose

---

## 🛠️ Instalação

### 1. Clone o repositório
```bash
git clone https://github.com/Ainysecs/SakaBOT.git
cd SakaBOT
```
### 2. Configure as variáveis de ambiente
```bash
cp config/.env.example .env
```
> Edite .env com suas credenciais

### 3. Execute com Docker (recomendado)
```bash
docker compose up -d --build
```
> O keep‑alive é ativado automaticamente em ambientes de produção.

---

## 🔨 Alternativa: Execução local (desenvolvimento)
### Linux/macOS
```bash
python -m venv venv
source venv/bin/activate
```

### Windows
```bash
python -m venv venv
venv\Scripts\activate
```

### Execução do Bot
```bash
pip install -r requirements.txt
python3 saka.py
```
> ⚠️ uvloop não possui suporte nativo no Windows – será ignorado automaticamente.

---

## 📦 Histórico de Versões
As mudanças de cada versão estão documentadas nas Releases do GitHub.

## ❓ Resolução de Problemas
Consulte o [Guia de Solução de Problemas](TROUBLESHOOTING.md) para ajuda com integrações, variáveis de ambiente, deploy. etc.

## 🤝 Contribuições
Sinta‑se à vontade para abrir Issues ou enviar Pull Requests. Toda ajuda é bem‑vinda!
