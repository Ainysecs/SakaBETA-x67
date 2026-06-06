Aqui está o seu README reformulado! Ele mantém exatamente o design e a estrutura impecáveis que você já tinha, mas agora inclui o selo do Docker e a divisão elegante entre "Produção (Docker)" e "Desenvolvimento (Local)".
Você pode simplesmente copiar tudo aqui embaixo e substituir o seu arquivo inteiro:
```markdown
# 🤖 Saka Bot
![Docker](https://img.shields.io/badge/docker-%230db7ed.svg?style=for-the-badge&logo=docker&logoColor=white) ![Python 3.14](https://img.shields.io/badge/python-3.14.3-blue.svg?style=for-the-badge&logo=python&logoColor=white)

A **Saka** é um bot para Discord focado em automação, gestão de servidores e ferramentas úteis para a comunidade.

---

## ⚙️ Status do Ambiente
* **Hospedagem:** Render
* **Ping:** UptimeRobot
* **Versão do Python:** 3.14.3
* **Status:** Online

---

## 🚀 Comandos da Saka

### ⚙️ Administração (Sistema)
*Painel de controle técnico para gerir o núcleo do bot. Permite atualizar configurações em tempo real e monitorar o desempenho dos módulos.*

| Comando | Descrição | Modo |
| :---: | :--- | :---: |
| `/sync` | Sincronização e limpeza do cache. | `⚡ Híbrido` |
| `/reload` | Recarrega módulos (Cogs). | `⚡ Híbrido` |
| `/cogs` | Monitoramento dos módulos. | `⚡ Híbrido` |
| `/stats` | Performance e uptime. | `⚡ Híbrido` |

### 🛡️ Moderação (Servidor)
*Ferramentas essenciais para a staff manter a comunidade limpa, organizada e segura, agilizando as tarefas diárias de moderação.*

| Comando | Descrição | Modo |
| :---: | :--- | :---: |
| `/clear` | Limpeza de histórico. | `Apenas Slash` |
| `/member` | Gestão de membros (list, add, remove, edit). | `Apenas Slash` |

### 🧩 Extras & Utilidades
*Sistemas auxiliares, integrações de APIs externas e painéis interativos criados para facilitar o suporte e o dia a dia dos membros.*

| Comando | Descrição | Modo |
| :---: | :--- | :---: |
| `/help` | Lista de comandos interativa. | `⚡ Híbrido` |
| `/support` | Canal de atendimento (SAC). | `Apenas Slash` |
| `/gcmd` | Comandos gerais/Painel fixo. | `Apenas Slash` |
| `/rmural` | Remoção/gerenciamento de mural. | `Apenas Slash` |

### 🌐 Área Pública (Comunitários)
*Recursos interativos e de entretenimento focados no utilizador final.*

| Comando | Descrição | Modo |
| :---: | :--- | :---: |
| `/ai` | Interação com IA (texto/imagem). | `⚡ Híbrido` |

---

> ℹ️ **Nota de Compatibilidade:** > - Comandos marcados com `⚡ Híbrido` aceitam prefixo `!` e `slash (/)`. 
> - Comandos marcados como `Apenas Slash` funcionam **exclusivamente** através de `slash (/)`.

---

## 🛠️ Como Instalar e Executar

> 💅 **Nota da Realeza:** A partir da versão v3.0, a arquitetura da Saka foi completamente conteinerizada. O uso do **Docker** é o padrão recomendado para garantir a máxima performance (`uvloop` nativo) e isolamento perfeito do sistema.

### ⚙️ Passo 1: Preparação do Ambiente
1. Clone o repositório:
```bash
git clone [https://github.com/Ainysecs/SakaBOT.git](https://github.com/Ainysecs/SakaBOT.git)
cd SakaBOT

```
 2. Configure as credenciais (.env):
> Crie uma cópia do arquivo .env.example (localizado dentro da pasta config), remova o .example do nome e mova-o para a raiz do projeto. Pelo terminal:
> 
```bash
cp config/.env.example .env

```
### 🐳 Passo 2: Via Docker (Recomendado / Produção)
Com o Docker e o Docker Compose instalados na sua máquina, execute na raiz do projeto:
```bash
docker compose up -d --build

```
*O contêiner construirá a imagem otimizada e ativará automaticamente o servidor de persistência (keep_alive) caso detecte um ambiente de produção no Render.*
### 💻 Passo 2 Alternativo: Inicialização Local (Apenas Dev)
Se você for apenas realizar testes locais nas Cogs e não quiser usar o Docker (Requer **Python 3.14.x**):
 1. Instale as dependências:
```bash
pip install -r requirements.txt

```
 2. Inicie o bot:
```bash
python saka.py

```
*Nota: O recurso de performance extrema (uvloop) será ignorado de forma segura caso você esteja testando em um ambiente Windows.*

## ❓ Problemas ou Dúvidas?
Se você tiver dificuldades com as credenciais do Google Sheets, variáveis no Render ou outras coisas, consulte o Guia de Resolução de Problemas para ver as instruções detalhadas.

## 📝 Contribuição
Sinta-se à vontade para abrir uma Issue ou enviar um Pull Request para melhorias!