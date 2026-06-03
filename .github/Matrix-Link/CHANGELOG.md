# Changelog - Matrix-Link Sub-Project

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

---

<details>
<summary><strong>Expandir: Módulo Advanced</strong></summary>
## [Advanced] - v1.1
🌐 Visão Geral da Release
A versão 1.1.0 foca na evolução da Experiência do Usuário (UX) no terminal e na flexibilidade do ecossistema, transformando o Matrix-Link em um sistema de comunicação híbrido. O cliente foi completamente refatorado para Orientação a Objetos (POO) e agora suporta nativamente Salas Públicas (sem blindagem) rodando simultaneamente na mesma infraestrutura das salas criptografadas, sem gerar falsos positivos de interceptação.


### 🚀 Adicionado
Bypass Criptográfico (Modo Público): Salas acessadas com a senha em branco desativam o cálculo PBKDF2/HMAC/XOR dinamicamente. Isso permite tráfego em texto plano legível para qualquer usuário da sala, eliminando alertas de adulteração.

### Smart Host Parsing: O terminal agora interpreta o formato de rede padrão IP:Porta diretamente no primeiro input (ex: 192.168.0.5:8888), agilizando conexões táticas.

### Fallbacks de Emergência: Geração autônoma de User ID (ex: Anon_4592) baseado em timestamp e alocação automática para a sala de acesso Global caso o operador inicialize o sistema sem preencher os dados.


### 🎨 Modificado
Arquitetura Orientada a Objetos: Transição do script procedural (funções soltas) para as instâncias especializadas ChatClient (Kernel da aplicação) e NativeCipher (Motor de Criptografia).

### Hardening de Segurança: Implementação da biblioteca secrets (criptograficamente segura) para geração de Salt, IV e cálculo de renomeação do Radar de Clones, substituindo geradores randômicos não-seguros.

### Tipagem Estática: Inclusão nativa do módulo typing (Tuple, Set, List) em toda a estrutura do cliente para maior robustez e controle de memória.


---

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