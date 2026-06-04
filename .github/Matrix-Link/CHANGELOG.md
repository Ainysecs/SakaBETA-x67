# 🌐 Matrix-Link[cite: 1]

Toda a documentação oficial de mudanças do ecossistema de comunicação privada **Matrix-Link**[cite: 1].

---

## 🚀 [Pro] - v2.0
> *[o desenvolvimento deste módulo ainda não foi iniciado]*[cite: 1]

<details>
<summary><strong>Expandir: Código Completo (Pro)</strong></summary>

Arquitetura Pro a ser definida.[cite: 1]

</details>

---

<details open>
<summary><strong>Expandir: Módulo Advanced (v1.1)</strong></summary>

## ⚡ [1.1] - 2026/06[cite: 1]

### ➕ Adicionado
* **Servidor:** Tabela de roteamento em tempo real acessível via comando local `/list`[cite: 1].
* **Servidor:** Comandos táticos (`/kick` e `/ban`) com suporte a filtragem seletiva por `ip:`, `user:` e `sala:`[cite: 1].
* **Servidor:** Envio de payload de notificação (`{"cmd": "kick"}`) alertando clientes desconectados por infração no servidor[cite: 1].
* **Servidor:** Flag `SO_REUSEADDR` implementada no socket para permitir reinicialização rápida da porta após interrupções (bypass de *TIME_WAIT*)[cite: 1].
* **Client:** Suíte de comandos locais invisíveis não-roteáveis (`/clear`, `/history`, `/info`, `/panic`)[cite: 1].
* **Client:** Botão de pânico (`/panic`) simulando um log de verificação de disco no Windows 10 para camuflagem imediata de tela[cite: 1].
* **Client:** Buffer cumulativo de stream TCP (`4096 bytes`) mitigando anomalias de fragmentação e *packet sticking*[cite: 1].
* **Client:** Filtro lógico passivo que descarta localmente pacotes de metadados pertencentes a salas (`room_id`) divergentes[cite: 1].
* **Client:** Smart Host Parser permitindo inicialização rápida no formato `IP:PORTA`[cite: 1].
* **Client:** Histórico rotativo em memória limitando o armazenamento local visual às últimas 50 mensagens[cite: 1].

### 🔄 Mudanças
* **Sistema:** Arquitetura do cliente totalmente refatorada de procedural para Programação Orientada a Objetos (POO)[cite: 1].
* **Sistema:** Tráfego de rede migrado de strings em texto puro para pacotes estruturados via JSON (chaves `room`, `user` e `msg`)[cite: 1].
* **Servidor:** Evolução de "Hub Cego" para "Metadata Relay" – roteia conexões analisando chaves externas sem quebrar o sigilo da mensagem (E2EE)[cite: 1].
* **Client:** Interface atualizada com códigos de controle ANSI (`\r\033[K`) para evitar sobreposição assíncrona de texto no prompt durante a digitação[cite: 1].

### 🛡️ Segurança
* **Sistema:** Autenticação de integridade via HMAC-SHA256; pacotes com hashes adulterados na rota são rejeitados e sinalizados na interface[cite: 1].
* **Sistema:** Derivação de chaves atualizada para o padrão PBKDF2 (SHA-256, 16-byte Salt, 100.000 iterações), repelindo quebras por força bruta[cite: 1].
* **Sistema:** Criptografia de fluxo dinâmico XOR repensada para operar em blocos de 32 bytes sincronizada a um IV (*Initialization Vector*)[cite: 1].
* **Servidor:** Implementação de `threading.Lock()` global no acesso ao dicionário de roteamento para prevenir concorrência (*Race Conditions*)[cite: 1].
* **Servidor:** Firewall interno ativo derrubando tentativas de conexão de IPs listados no cache de banimento antes da alocação de threads[cite: 1].
* **Client:** Radar de autodefesa ativado; o nó executa auto-renomeação randômica ao detectar tentativa de usurpação (*spoofing*) do próprio alias na rede[cite: 1].

</details>

---

<details>
<summary><strong>Expandir: Módulo Legacy (v1.0)</strong></summary>

## 🕰️ [1.0] - 2026/06[cite: 1]

### ➕ Adicionado
* **Sistema:** Primeira interação funcional do módulo base operando sobre sockets puros (TCP/IPv4)[cite: 1].
* **Servidor:** Rotina de tráfego em *broadcast*, atuando como repetidor cego para todos os nós conectados na rede local[cite: 1].
* **Servidor:** Gerenciamento de conexões multi-thread nativo instanciado via `daemon=True`[cite: 1].
* **Servidor:** Sistema de auto-limpeza de conexões defeituosas por falha de recebimento (*Memory Leak Prevention*)[cite: 1].
* **Client:** Fallbacks automáticos em tempo de inicialização CLI (assumindo porta `5555` e `127.0.0.1`)[cite: 1].
* **Client:** Desconexão segura e fechamento limpo de soquete via palavra-chave `sair`[cite: 1].

### 🛡️ Segurança
* **Client:** Implementação embrionária de cifra XOR simétrica reversível (Client-Side) atrelada ao tamanho cíclico do payload[cite: 1].
* **Client:** Hardening de input exigindo tamanho mínimo obrigatório de 8 caracteres para a chave de criptografia local[cite: 1].
* **Server:** Blindagem arquitetural por ignorância; o servidor apenas retransmite as strings criptografadas sem interpretador próprio[cite: 1].

### 🗑️ Obsoleto
* **Sistema:** modelo de mensagens monolíticas (`[Nome]: Texto`)[cite: 1].
* **Sistema:** Limitação conceitual de ambiente sem isolamento (*Global Only*)[cite: 1].

</details>
