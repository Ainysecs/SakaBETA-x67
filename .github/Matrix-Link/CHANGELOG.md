# Changelog - Matrix-Link Sub-Project

Toda a documentação oficial de mudanças do ecossistema de comunicação privada **Matrix-Link**.

---

## [Pro / Atual] - v2.0
> *[o desenvolvimento deste módulo ainda não foi iniciado]*

### 🌐 Visão Geral da Release
[x]

### 🚀 Modificações e Novidades
- [x]
- [x]

<details>
<summary><strong>Expandir: Código Completo (Pro)</strong></summary>

```python
# Cole o script completo do matrix-client-cli e/ou matrix-server-cli da versão Pro aqui.
```

---

</details>
[1.1.0] - Advanced
🌐 Visão Geral da Release
A versão 1.1.0 foca na evolução da Experiência do Usuário (UX) no terminal e na flexibilidade do ecossistema, transformando o Matrix-Link em um sistema de comunicação híbrido. O cliente foi completamente refatorado para Orientação a Objetos (POO) e agora suporta nativamente Salas Públicas (sem blindagem) rodando simultaneamente na mesma infraestrutura das salas criptografadas, sem gerar falsos positivos de interceptação.


🚀 Adicionado
Bypass Criptográfico (Modo Público): Salas acessadas com a senha em branco desativam o cálculo PBKDF2/HMAC/XOR dinamicamente. Isso permite tráfego em texto plano legível para qualquer usuário da sala, eliminando alertas de adulteração.

Smart Host Parsing: O terminal agora interpreta o formato de rede padrão IP:Porta diretamente no primeiro input (ex: 192.168.0.5:8888), agilizando conexões táticas.

Fallbacks de Emergência: Geração autônoma de User ID (ex: Anon_4592) baseado em timestamp e alocação automática para a sala de acesso Global caso o operador inicialize o sistema sem preencher os dados.


🎨 Modificado
Arquitetura Orientada a Objetos: Transição do script procedural (funções soltas) para as instâncias especializadas ChatClient (Kernel da aplicação) e NativeCipher (Motor de Criptografia).

Hardening de Segurança: Implementação da biblioteca secrets (criptograficamente segura) para geração de Salt, IV e cálculo de renomeação do Radar de Clones, substituindo geradores randômicos não-seguros.

Tipagem Estática: Inclusão nativa do módulo typing (Tuple, Set, List) em toda a estrutura do cliente para maior robustez e controle de memória.


---