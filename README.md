# Laboratório Brasil Aberto

Laboratório pessoal para explorar o Brasil por meio de dados públicos e fontes oficiais, e experimentar tecnologias em Python, Java, Go e Rust com desenvolvimento orientado por especificação ([Spec Kit](https://github.com/github/spec-kit)).

Explorar → coletar → entender → experimentar → comparar → decidir.

## Estado atual (18/12/2026)
- **13 experimentos concluídos** (E0 a E12), em Python, Java, Go e Rust, respondendo as seis perguntas-guia só com fontes oficiais. Cada um tem `RESULTS.md` em `specs/`.
- **Fase de arquitetura do produto concluída:** monólito modular em Python no GCP, decidido nas ADRs 0006 a 0014. O próximo passo é o repositório do produto, começando pela pergunta 6 de ponta a ponta.
- **Próximos estudos no laboratório:** Dagster sem daemon, trilha de RAG (R0 a R9), agentes com A2A (A1) e Kubernetes local (E13).

## Onde está cada coisa
| O quê | Onde |
|---|---|
| Painel do laboratório (visão geral, linha do tempo, linguagens, APIs, fluxogramas, system design e arquitetura) | [`docs/painel/index.html`](docs/painel/index.html): abra no navegador |
| Trilha de RAG: cada passo com a hipótese, as rodadas e a escolha | [`docs/painel/trilha-rag.html`](docs/painel/trilha-rag.html), gerada com `rag-trilha pagina` (artefato privado no claude.ai, https://claude.ai/artifact/9zNPKUj3om56ou6qRxiHU8) |
| Roteiro e próximos experimentos | [`docs/roteiro.md`](docs/roteiro.md) |
| Arquitetura do produto: checklist e decisões | [`docs/arquitetura-produto.md`](docs/arquitetura-produto.md) |
| Diagramas (C4, ingestão, leitura e chat) | [`docs/arquitetura-diagramas.md`](docs/arquitetura-diagramas.md) |
| Decisões de arquitetura (ADRs) | [`docs/adr/`](docs/adr/) |
| Lições de system design por experimento | [`docs/system-design.md`](docs/system-design.md) |
| Trilha de estudo (temas, perguntas e respostas) | [`docs/trilha-de-estudo.md`](docs/trilha-de-estudo.md) |
| Regras do projeto | [`.specify/memory/constitution.md`](.specify/memory/constitution.md) |
| Fontes: catálogo e fichas | [`discovery/sources.json`](discovery/sources.json) e [`discovery/fichas/`](discovery/fichas/) |
| Contratos OpenAPI | [`contracts/`](contracts/) |
| Código dos experimentos | `experiments/<linguagem>/` |

## Preparação (macOS)
1. Instale as ferramentas, se ainda não tiver:
   ```bash
   brew install uv git
   brew install --cask visual-studio-code
   ```
   Python 3.11 ou superior é necessário. O JDK só será preciso a partir do E4.
2. Instale o Claude Code (incluído nos planos pagos do Claude) e confirme com `claude --version`:
   ```bash
   curl -fsSL https://claude.ai/install.sh | bash
   # ou: brew install --cask claude-code
   ```
   Documentação oficial: https://code.claude.com/docs/en/setup. Se preferir usar dentro do editor, há também a extensão do Claude Code para o VS Code.
3. Inicialize o git, porque o Spec Kit cria uma branch por funcionalidade:
   ```bash
   cd laboratorio-brasil-aberto
   git init && git add . && git commit -m "Kit inicial"
   ```
4. Se quiser o CLI do Spec Kit na sua máquina (para atualizar templates, adicionar presets ou integrações):
   ```bash
   uv tool install specify-cli
   ```
   Este kit foi gerado com o Spec Kit `1.4.1.dev0`, logo depois da versão estável `v1.4.0` (10/11/2026). Para fixar uma versão, siga o guia de instalação: https://github.github.io/spec-kit/installation.html

## Como conduzir um experimento
1. Abra a pasta no VS Code e rode `claude` no terminal, na raiz.
2. A constituição já está escrita. Se quiser refinar, use `/speckit-constitution`.
3. Siga o arquivo `docs/prompts/E0-inventario-fontes.md`: `/speckit-specify`, `/speckit-plan`, `/speckit-tasks`, revise, `/speckit-implement` e `/speckit-converge`. O converge compara o código com a spec, o plano e as tarefas e cria tarefas para o que faltar: alterne implement e converge até ele responder `Converged`.
   - Portões de qualidade opcionais, para funcionalidades maiores: `/speckit-clarify` (antes do plano), `/speckit-checklist` e `/speckit-analyze` (coerência entre spec, plano e tarefas).
   - Se o fluxo completo ficar pesado para experimentos pequenos, experimente o preset enxuto: `specify preset add lean` (requer o CLI do passo 4). Ele troca os templates longos por prompts curtos, com menos estrutura e menos tokens.
4. Rode o resultado localmente (as fontes públicas são acessadas da sua máquina), guarde o relatório em `discovery/reports/` e preencha o `RESULTS.md`.
5. Traga o relatório para a conversa para revisarmos as hipóteses e decidirmos o próximo experimento.

## Segredos
Chaves e tokens ficam em `.env` (veja `.env.example`) e nunca são versionados.

## Aviso
Os dados e as classificações de acesso deste repositório são hipóteses até a verificação. Respostas jurídicas e financeiras produzidas com estas ferramentas não substituem aconselhamento profissional.
