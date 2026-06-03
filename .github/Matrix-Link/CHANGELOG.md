# Changelog - Matrix-Link

Toda a documentação oficial de mudanças do ecossistema de comunicação privada **Matrix-Link**.

---

## [Pro] - v2.0
> *[o desenvolvimento deste módulo ainda não foi iniciado]*

### 🌐 Visão Geral da Release
[x]

### 🚀 Modificações e Novidades
- [x]
- [x]

<details>
<summary><strong>Expandir: Código Completo (Pro)</strong></summary>

```python
uma ideia futura, nada concretizado.
```
</details>


---


<details>
<summary><strong>Expandir: Módulo Advanced</strong></summary>
## [Advanced] - v1.1

### 🌐 Visão Geral da Release
Esta versão marca a obsolescência da comunicação crua (Legacy) e introduz um ecossistema Híbrido Orientado a Metadados. O cliente sofreu refatoração total para POO (Programação Orientada a Objetos) com suporte a pacotes JSON. O servidor evoluiu de um Hub Cego para um *Metadata Relay* inteligente: ele analisa o encapsulamento externo dos pacotes JSON para aplicar administração tática e roteamento seguro, mantendo-se perfeitamente cego ao conteúdo da mensagem criptografada (End-to-End Encryption intocada).

### 🚀 Inteligência do Servidor (Server-Side)
- **Leitura Parcial Dinâmica:** O servidor intercepta e decodifica apenas as chaves de metadados (`room` e `user`) dos pacotes JSON no ato do roteamento.
- **Tabela de Roteamento em Tempo Real:** O comando `/list` exibe instantaneamente o mapa da rede (IP, Porta, User e Sala atual) para análise do operador.
- **Bloqueio no Portão (Firewall Interno):** Ips marcados são impedidos de estabelecer conexão no nível da chamada de socket. A conexão é barrada e derrubada antes mesmo da Thread de tratamento ser gerada.
- **Multithreading Seguro (`threading.Lock`):** Implementação de travas de memória (`lista_lock`) para prevenir *Race Conditions* (condição de corrida) ao modificar o dicionário global `clientes_conectados` durante roteamentos simultâneos intensos.
- **Reutilização Rápida de Porta:** Adição do flag `SO_REUSEADDR` permitindo ao servidor reiniciar e escutar a mesma porta imediatamente após um crash ou fechamento abruto (`Ctrl+C`), ignorando o *TIME_WAIT* do sistema operacional.

### 🛡️ Administração Tática e Targeting Direcionado (Server-Side)
Comandos nativos no prompt do servidor para neutralização de nós indesejados (via `/kick` e `/ban`):
- **Alvo por Máquina (`ip:`):** Remove ou baniu um IP específico. (Ex: `/ban ip:192.168.1.15`).
- **Alvo por Identidade (`user:`):** Localiza e bane apelidos nocivos de maneira global e permanente nas listas de verificação dinâmica do loop.
- **Isolamento e Obliteração de Canal (`sala:`):** Capacidade de derrubar simultaneamente todos os clientes abrigados sob um mesmo Room ID. (Ex: `/kick sala:OperacaoFantasma`).
- **Comunicação de Obliteração:** Ao aplicar uma penalidade, o servidor avisa o cliente do banimento injetando um pacote forçado `{"cmd": "kick", "msg": "Motivo"}` diretamente na rede antes de fechar a porta.

### 🚀 Recursos Avançados (Client-Side)
- **Modo Híbrido (Bypass Criptográfico):** Inicializar o cliente com a senha vazia desativa a suite criptográfica (NativeCipher) instantaneamente. Transforma o terminal num chat legível (texto plano) sem gerar alertas falsos de adulteração MAC na rede.
- **Isolamento Ativo de Tráfego:** Filtro lógico que descarta silenciosamente qualquer pacote cuja chave `"room"` seja divergente do `room_id` atual do operador.
- **Tratamento de Stream TCP:** Implementação de buffer cumulativo (`4096 bytes`) para prevenir colamento de pacotes (*packet sticking*), reconstruindo strings divididas usando *newlines* (`\n`).
- **Radar de Clones e Autodefesa:** Ao identificar a duplicação do próprio nome na rede, o cliente alerta e executa uma auto-renomeação randômica de segurança (Ex: `User` vira `User_394`).
- **Interface Anti-Sobreposição:** Códigos de controle de terminal (`\r\033[K`) asseguram que mensagens recebidas desenhem por cima do histórico sem quebrar a string do teclado em progresso de digitação.

### 🛠️ Suíte de Comando e Fallbacks (Client-Side)
- **Comandos Locais Invisíveis (Não Roteáveis):** `/clear` (limpeza nativa de tela `cls/clear`), `/history` (imprime buffer isolado das 50 últimas interações) e `/info` (lista os nós online na sua sala).
- **Botão de Ejeção (`/panic`):** Camuflagem imediata que sobrepõe o terminal com um log estático simulando uma reparação de disco (`chkdsk`) no Windows 10.
- **Smart Host Parser:** Suporta entrada rápida no padrão `IP:PORTA` no input de inicialização, fatiando os tipos para a tupla de conexão socket adequadamente.

### 🔒 Criptografia Reforçada (Client-Side)
- Transição da cifra pura de Strings legível (XOR básico) para uma cadeia dupla matemática nativa forte:
  1. **PBKDF2-HMAC (Derivação):** Hashing robusto usando o algoritmo SHA-256 da string da senha aliada a um salto (`salt`) aleatório sobre 100.000 repetições de laço (Hardening Anti-Brute-Force).
  2. **Cifra de Fluxo Dinâmica:** Um gerador XOR sequencial acoplado a um IV (*Initialization Vector*) e um *keystream block* fragmentado em pedaços de 32 bytes para prevenir quebras lineares do texto.
  3. **Validador de Integridade (HMAC-SHA256):** Qualquer adulteração sofrida na rota será invalidada e exibirá uma tarja de violação no cliente local, impossibilitando injetar comandos de tela mal-intencionados.
</details>




<details>
<summary><strong>Expandir: Módulo Legacy</strong></summary>
## [Legacy] - v1.0

### 🌐 Visão Geral da Release
Primeira interação funcional do módulo de comunicação de emergência. A arquitetura foi desenhada sobre sockets crus (TCP/IPv4) operando em um modelo de tráfego direto de strings. O foco desta versão é puramente viabilizar a troca de mensagens criptografadas em um ambiente de terminal cego, sem depender de pacotes complexos, metadados ou salas.

### 🚀 Recursos Base (Client & Server)
- **Roteamento Hub Cego (Broadcast):** O servidor atua estritamente como um repetidor de rede. Toda mensagem recebida de um nó é retransmitida para todos os outros clientes conectados (`transmitir_mensagem`), sem distinção de salas ou canais.
- **Conexão TCP Simplificada:** Rotinas de inicialização via CLI com validação de loops `while`. Possui fallback automático para porta padrão (`5555`) e rede local (`127.0.0.1` ou `0.0.0.0` no binding do servidor) caso o operador pressione Enter.
- **Gerenciamento Multi-Thread:** O servidor cria uma thread dedicada (`daemon=True`) para cada nova conexão aceita, suportando múltiplos clientes simultâneos. O cliente utiliza o mesmo sistema para escutar a rede em background enquanto o usuário digita.
- **Auto-Limpeza de Conexões:** O servidor gerencia quedas brutas ativamente. Se o `send` de uma retransmissão falhar, o soquete defeituoso é fechado e limpo da lista global de conexões instantaneamente, evitando vazamentos de memória (memory leaks).
- **Desconexão Graciosa (Client):** O cliente intercepta a string exata `sair` no input para fechar o socket e encerrar o script de forma limpa.

### 🛡️ Criptografia & Blindagem
- **Cifra XOR Nativa (Client-Side):** Implementação de uma função simétrica reversível de criptografia baseada em operações XOR bit a bit (`^`). A chave se repete ciclicamente pelo tamanho da mensagem.
- **Ignorância Criptográfica (Server-Side):** O servidor trafega as strings sem nenhum conhecimento da chave secreta. O processamento da cifra é estritamente de ponta a ponta.
- **Hardening de Chave:** O loop de inicialização do cliente exige obrigatoriamente que a chave secreta tenha pelo menos 8 caracteres para dificultar quebras locais.

### ⚠️ Limitações Conhecidas (Arquitetura Legacy)
- **Mensagens Monolíticas:** O formato `[Nome]: Mensagem` é concatenado e criptografado como um bloco único de texto. Não há envio de dados estruturados (JSON).
- **Ausência de Isolamento:** Como não há conceito de salas, todos os clientes conectados ao IP/Porta do servidor caem na mesma conversa global.
- **Interface Estática:** Terminal monocromático, dependente apenas de formatação de string no prompt.
- **Conflito de Buffer de Tela:** A recepção assíncrona de pacotes desenha por cima da string `[Você]: ` no cliente, o que pode causar sobreposição visual temporária se o usuário estiver digitando simultaneamente.
</details>




