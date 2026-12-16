# Implementation Plan: E10 — Normas de trânsito: texto vigente, alterações e orientações oficiais

**Branch**: `012-normas-transito` | **Date**: 2026-12-16 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/012-normas-transito/spec.md`

## Summary

Um serviço Python novo (`normas-transito`) responde o texto vigente de qualquer dispositivo do CTB. A resposta traz o estado (em vigor, revogado, vetado), a lista de alterações, a vigência como a fonte escreve e a citação completa. O serviço também oferece o roteiro curado "acidente de trânsito" e as orientações de órgãos públicos, separadas do texto da lei.

**A sondagem mudou a fonte principal (research R3):**
- o Planalto encerra a conexão de clientes que se identificam;
- a busca do LexML exige um desafio anti-robô;
- nenhum dos dois é contornado.

A fonte passa a ser a **compilação vigente da Câmara publicada pela API pública do normas.leg.br**. Ela responde ao cliente identificado, declara licença CC BY 4.0, está tão atualizada quanto a do Planalto e traz um dispositivo por parágrafo, sem redações antigas riscadas.

**Como o serviço trabalha:**
- as anotações da compilação viram a lista de alterações e a vigência, sem cálculo de vacância;
- a compilação fica guardada em disco, com UUID da versão e `sha256`, e é renovada a cada 24 h só se a versão mudou;
- o Planalto e as "vides" do Senado servem à conferência manual.

## Technical Context

**Language/Version**: Python 3.11+ (local 3.15.3 via `uv`), como o E1, o E2 e o E3

**Primary Dependencies**: FastAPI, uvicorn, httpx (assíncrono), prometheus-client. HTML lido com `html.parser` da biblioteca padrão, sem dependência nova (R1).

**Storage**: arquivo em disco com a última compilação lida (`dados/copias/ctb-compilacao.html` e `.json`, fora do Git), árvore em memória; curadoria do roteiro e das orientações em JSON versionado (R6, R9, R10)

**Testing**: pytest, respx, jsonschema e openapi-spec-validator, com a rede bloqueada; fixtures do extrato da compilação (sem `<head>`) e HTML sintético dos casos difíceis (R12)

**Target Platform**: máquina local (macOS arm64)

**Project Type**: web service

**Performance Goals**: p95 < 500 ms nas consultas a dispositivo e ao roteiro depois da primeira coleta (SC-006); a leitura da compilação inteira (800 KB) acontece só na renovação

**Constraints**:
- nenhum contorno de bloqueio de fonte;
- nenhum cálculo de vacância;
- só o `<body>` da compilação é lido;
- sem texto livre nos pedidos;
- `aviso` fixo em toda resposta;
- leitura que falha de forma explícita quando a estrutura muda (FR-012)

**Scale/Scope**: um documento (CTB), cerca de 381 artigos, 2.704 parágrafos e 693 anotações; 4 sessões curtas

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Como o plano atende | Situação |
|---|---|---|
| I. Fontes oficiais primeiro | Texto do normas.leg.br (Senado e Câmara); conferência no Planalto e no Senado; orientações só de órgãos públicos (R3, R10) | ✅ |
| II. Rastreabilidade | `meta` com fonte, URL, versão (UUID), `sha256`, licença e coleta; `citacao` com norma e dispositivo; `vigencia` em todo dispositivo, ou o motivo de não haver (R5) | ✅ |
| III. Verificar antes de afirmar | Acesso, formato, licença e atualização sondados em 2026-12-16 com grau registrado; o que faltou (páginas de orientação, convenção do LexML, Lei 9.610) fica [não verificado] até a ficha (US1) | ✅ |
| IV. Testes sem rede | Suíte com rede bloqueada; sondagem e verificação real só em scripts manuais, com data | ✅ |
| V. Resiliência | Prazo de 15 s, cópia em disco com validade de 24 h, renovação só se a versão mudar, cópia anterior servida e marcada quando a fonte ou a leitura falham (R6) | ✅ |
| VI. Contrato como fronteira | `contracts/normas-transito/openapi.yaml` v1, problem+json com `cobertura` no 404, respostas validadas nos testes | ✅ |
| VII. Privacidade | Pedidos sem texto livre; propriedades do documento (nome de servidor) nunca lidas nem versionadas, com teste nas fixtures (R7, R8) | ✅ |
| VIII. Cautela jurídica | Texto da lei e orientação em campos separados e rotulados; `aviso` fixo; "não encontrei" com cobertura; vigência como a fonte escreve; teste de expressões proibidas (R5, R11) | ✅ |
| IX. Segredos | Nenhuma chave | ✅ |
| X. Simplicidade | Sem banco, sem dependência para HTML, sem segunda fonte em tempo de consulta, sem ingestão agendada | ✅ |

Pós-design: sem mudança. Nada a justificar em Complexity Tracking.

**Desvio da spec, previsto nela:** a premissa "o texto compilado do Planalto é a fonte principal" muda para o normas.leg.br, como a própria spec admite ("se a ficha mostrar o contrário, a fonte principal muda, com o motivo registrado"). O motivo está na R3, e o RESULTS registra a troca. Os critérios de sucesso não mudam: o SC-001 continua conferindo contra o texto compilado oficial do Planalto, à mão.

## Project Structure

### Documentation (this feature)

```text
specs/012-normas-transito/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/README.md            # aponta para contracts/normas-transito/openapi.yaml
├── sondagem-2026-12-16/           # metadados, cabeçalhos e extrato da compilação sem <head>
├── checklists/requirements.md
└── tasks.md                       # /speckit-tasks
```

### Source Code (repository root)

```text
discovery/fichas/
├── normas-leg-br.md               # NOVA (US1): fonte principal
├── planalto-legislacao.md         # NOVA (US1): bloqueio do cliente identificado, uso na conferência
├── lexml.md                       # NOVA (US1): URN, desafio na busca, OAI 503
├── senado-legislacao.md           # NOVA (US1): "vides"
└── orientacoes-transito.md        # NOVA (US1): páginas da PRF e da Senatran avaliadas
discovery/sources.json             # planalto-legislacao, lexml e as novas fontes conferidas

contracts/normas-transito/openapi.yaml

experiments/python/normas-transito/
├── pyproject.toml
├── README.md
├── curadoria/
│   ├── roteiro-acidente.json      # US3
│   └── orientacoes.json           # US4
├── src/normas_transito/
│   ├── __main__.py, api.py, config.py, erros.py, registro.py, metricas.py, relogio.py   # adaptados do E3
│   ├── fonte_normas.py            # metadados e binário do normas.leg.br, prazo, User-Agent identificado
│   ├── leitura.py                 # HTML → árvore de dispositivos; falha explícita (FR-012)
│   ├── anotacoes.py               # gramática das anotações → Alteracao e vigência (R4, R5)
│   ├── copia.py                   # cópia em disco, validade, renovação por UUID, consulta única (R6)
│   ├── dispositivos.py            # endereçamento (R7), ids, rótulos por extenso, citação
│   ├── roteiro.py                 # US3
│   └── orientacoes.py             # US4
├── scripts/
│   ├── verificar_compilacao.py    # manual, com rede
│   ├── medir_p95.py
│   └── conferir_orientacoes.py
└── tests/
    ├── fixtures/                  # extrato da compilação, HTML sintético, metadados
    ├── contrato.py
    ├── unit/                      # leitura, anotações, dispositivos, cópia, curadoria, expressões proibidas, fixtures sem dados pessoais
    └── integration/               # API: dispositivo, roteiro, orientações, falhas, operação

specs/012-normas-transito/RESULTS.md, verificacao-real-AAAA-MM-DD.md   # fechamento
docs/roteiro.md, docs/system-design.md                                # fechamento
```

**Structure Decision**: um serviço novo, no padrão dos serviços Python anteriores, porque a fonte e o ciclo de dados são diferentes (R2). As fichas vêm primeiro (US1), como a spec pede.

## Complexity Tracking

Sem violações.
