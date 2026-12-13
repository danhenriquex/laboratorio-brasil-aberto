# Specification Quality Checklist: E2 — Séries do Banco Central (SGS)

**Purpose**: Validate specification completeness and quality before proceeding to planning
**Created**: 2026-12-04
**Feature**: [spec.md](../spec.md)

## Content Quality

- [x] No implementation details (languages, frameworks, APIs)
- [x] Focused on user value and business needs
- [x] Written for non-technical stakeholders
- [x] All mandatory sections completed

## Requirement Completeness

- [x] No [NEEDS CLARIFICATION] markers remain
- [x] Requirements are testable and unambiguous
- [x] Success criteria are measurable
- [x] Success criteria are technology-agnostic (no implementation details)
- [x] All acceptance scenarios are defined
- [x] Edge cases are identified
- [x] Scope is clearly bounded
- [x] Dependencies and assumptions identified

## Feature Readiness

- [x] All functional requirements have clear acceptance criteria
- [x] User scenarios cover primary flows
- [x] Feature meets measurable outcomes defined in Success Criteria
- [x] No implementation details leak into specification

## Notes

- Iteração 1: a linha "Linguagem" nomeava a linguagem da implementação. Trocada por "Implementação: uma só, sem comparação entre linguagens", com a escolha deixada para o plano.
- A fonte aparece pelo que é (o Banco Central e a ficha `bcb-sgs`), como no E1, que cita o IBGE: é o domínio do experimento, não um detalhe de implementação. Os limites da fonte (janela de 10 anos, valores como texto) estão nas premissas porque definem o comportamento esperado.
- Iteração 2 (resposta à Pergunta 1, opção B): a User Story 5 passou a incluir as expectativas de mercado da pesquisa Focus, a fonte do Banco Central no formato OData. Entraram FR-023 a FR-026, SC-009, a entidade "Expectativa de mercado", quatro casos de borda e duas premissas (a ficha da fonte nova é a primeira tarefa da história, e a história sai do E2 se a ficha mostrar um impedimento). O timebox passou de "2 a 3" para 3 sessões, com a história 5 como a primeira a sair se o prazo apertar.
- FR-024 proíbe combinar expectativa e valor realizado num cálculo (diferença, "surpresa"): o serviço mostra os dois números e não interpreta (Constituição VIII). Quem consome decide o que fazer com eles.
- Nenhum marcador [NEEDS CLARIFICATION] restante.
- Items marked incomplete require spec updates before `/speckit-clarify` or `/speckit-plan`
