# Changelog - Matrix-Link

Toda a documentação oficial de mudanças do ecossistema de comunicação privada **Matrix-Link**. 
A formatação deste documento baseia-se no padrão da indústria [Keep a Changelog](https://keepachangelog.com/pt-BR/1.0.0/).

---

## [Pro] - v2.0
> *[o desenvolvimento deste módulo ainda não foi iniciado]*

<details>
<summary><strong>Expandir: Código Completo (Pro)</strong></summary>
```plaintext
Arquitetura Pro a ser definida.
```

</details>

---

<details>
<summary><strong>Expandir: Módulo Advanced (v1.1)</strong></summary>

## [1.1] - 2026/06

### Added
- **Server:** Tabela de roteamento em tempo real acessível via comando local `/list`.
- **Server:** Comandos táticos (`/kick` e `/ban`) com suporte a filtragem seletiva por `ip:`, `user:` e `sala:`.
- **Server:** Envio de payload de notificação (`{"cmd": "kick"}`) alertando clientes desconectados por infração no servidor.
- **Server:** Flag `SO_REUSEADDR` implementada no socket para permitir reinicialização rápida da porta após interrupções (bypass de *TIME_WAIT*).
- **Client:** Suíte de comandos locais invisíveis não-roteáveis (`/clear`, `/history`, `/info`, `/panic`).
- **Client:** Botão de pânico (`/panic`) simulando um log de verificação de disco no Windows 10 para camuflagem imediata de tela.
- **Client:** Buffer cumulativo de stream TCP (`4096 bytes`) mitigando anomalias de fragmentação e *packet sticking*.
- **Client:** Filtro lógico passivo que descarta localmente pacotes de metadados pertencentes a salas (`room_id`) divergentes.
- **Client:** Smart Host Parser permitindo inicialização rápida no formato `IP:PORTA`.
- **Client:** Histórico rotativo em memória limitando o armazenamento local visual às últimas 50 mensagens.

### Changed
- **Sistema:** Arquitetura do cliente totalmente refatorada de procedural para Programação Orientada a Objetos (POO).
- **Sistema:** Tráfego de rede migrado de strings em texto puro para pacotes estruturados via JSON (chaves `room`, `user` e `msg`).
- **Server:** Evolução de "Hub Cego" para "Metadata Relay" – roteia conexões analisando chaves externas sem quebrar o sigilo da mensagem (E2EE).
- **Client:** Interface atualizada com códigos de controle ANSI (`\r\033[K`) para evitar sobreposição assíncrona de texto no prompt durante a digitação.

### Security
- **Sistema:** Autenticação de integridade via HMAC-SHA256; pacotes com hashes adulterados na rota são rejeitados e sinalizados na interface.
- **Sistema:** Derivação de chaves atualizada para o padrão PBKDF2 (SHA-256, 16-byte Salt, 100.000 iterações), repelindo quebras por força bruta.
- **Sistema:** Criptografia de fluxo dinâmico XOR repensada para operar em blocos de 32 bytes sincronizada a um IV (*Initialization Vector*).
- **Server:** Implementação de `threading.Lock()` global no acesso ao dicionário de roteamento para prevenir concorrência (*Race Conditions*).
- **Server:** Firewall interno ativo derrubando tentativas de conexão de IPs listados no cache de banimento antes da alocação de threads.
- **Client:** Radar de autodefesa ativado; o nó executa auto-renomeação randômica ao detectar tentativa de usurpação (*spoofing*) do próprio alias na rede.

</details>

---

<details>
<summary><strong>Expandir: Módulo Legacy (v1.0)</strong></summary>

## [1.0] - 2026/06

### Adicionado
- **System:** Primeira iteração funcional do módulo base operando puramente sobre sockets puros (TCP/IPv4).
- **Server:** Rotina de tráfego em *broadcast*, atuando como repetidor cego para todos os nós conectados na rede local.
- **Server:** Gerenciamento de conexões multi-thread nativo instanciado via `daemon=True`.
- **Server:** Sistema de auto-limpeza de conexões defeituosas por falha de recebimento (*Memory Leak Prevention*).
- **Client:** Fallbacks automáticos em tempo de inicialização CLI (assumindo porta `5555` e `127.0.0.1`).
- **Client:** Desconexão segura e fechamento limpo de soquete via palavra-chave `sair`.

### Segurança
- **Client:** Implementação embrionária de cifra XOR simétrica reversível (Client-Side) atrelada ao tamanho cíclico do payload.
- **Client:** Hardening de input exigindo tamanho mínimo obrigatório de 8 caracteres para a chave de criptografia local.
- **Server:** Blindagem arquitetural por ignorância; o servidor apenas retransmite as strings criptografadas sem interpretador próprio.

### Obsoleto
- **Sistema:** Removido modelo de mensagens monolíticas (`[Nome]: Texto`) em prol de futuras estruturas em dicionários/objetos isolados.
- **Sistema:** Limitação conceitual de ambiente sem isolamento (*Global Only*), exigindo suporte futuro a instâncias de canal (Salas).

</details>
