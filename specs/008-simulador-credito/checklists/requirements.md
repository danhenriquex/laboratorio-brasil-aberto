# Specification Quality Checklist: E5 — Simulador de crédito (SAC e Price)

**Purpose**: Validate specification completeness and quality before proceeding to planning
**Created**: 2026-12-13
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

- Java aparece só no cabeçalho ("Input" e "Implementação"), porque a linguagem é dada pelo roteiro, como no E4. Requisitos, critérios e histórias não falam de tecnologia. O FR-008 descreve a propriedade (regras trocáveis e combináveis) e deixa o padrão de projeto para o plano.
- As três decisões de escopo foram tomadas pelo usuário em 2026-12-13, antes da spec: custos (IOF, seguro, tarifas e CET) dentro; taxa informada ou Selic do E2, à escolha do consumidor; carência e amortização extraordinária dentro. Por isso não há marcadores de esclarecimento.
- Pontos que o plano precisa confirmar na fonte oficial, com grau de verificação (Constituição III): as alíquotas e a vigência do IOF para pessoa física e jurídica (Decreto nº 6.306/2007 e alterações), a norma do CET e o seu método, a regra de vencimento, a regra do IOF incorporado e os limites padrão de entrada.
- Validação feita em uma iteração; um termo técnico no FR-005 ("aproximação binária") foi reescrito.
- Revisão de 2026-12-13, a pedido do usuário: a US4 passou a oferecer também a taxa média de mercado do Banco Central por modalidade (no mínimo veículos e imobiliário de pessoa física), com os cenários 2, 3, 5 e 8, os FR-020 a FR-023 ampliados, dois casos de borda (período ainda não publicado e modalidades com indexador), a entidade "Modalidade de crédito" e o SC-011. Os códigos das séries são [não verificados] e ficam para o plano. O catálogo do E2 precisa ganhar essas séries, uma mudança compatível no contrato dele; o plano confirma o caminho. Checklist revalidado: todos os itens continuam atendidos.
