# Verificação do R7 — 2026-12-28

Sem chamada paga: o R7 só lê as notas guardadas do R4.

## T010 — a rodada real

**Comando:** `uv run rag-trilha gate r7-gate-voyage`, em `experiments/python/rag-trilha`.

**Entrada:**
- **notas:** `notas/r4-voyage-artigo.json`, sha256 `c30d80ad280ad408e640894f88563e6bd177243384d11f9f16d331eb1bf7ad5c`;
- **reranker:** `mongodb/rerank-3` lendo o artigo, 30 candidatos por pergunta;
- **conjunto:** versão 1, 69 perguntas aprovadas: 10 fora do escopo e 59 que pedem resposta (46 para responder e 13 de caso concreto);
- **corpus:** `1bc08fd5-cf68-4863-a4f6-dfd07874aad1`.

**Saída:**

```text
gate r7-gate-voyage sobre r4-voyage-artigo: 69 perguntas (10 fora do escopo, 59 que pedem resposta)
AUC 0,998 [0,990, 1,000]
recusas certas 9 de 10 [0,700, 1,000]; sem motivo 2 de 59 [0,000, 0,085]
limiares de 0,587 a 0,645; limiar do produto 0,627 (só registro)
rodada gravada em rodadas/2026-12-28-145416-r7-gate-voyage
```

**Conferências:**
- **69 perguntas, 10 e 59:** confere.
- **SC-003, repetível:** a segunda rodada (14h54min17s) deu o mesmo `gate.json`, fora o `criada_em`. Ela foi apagada, e fica a primeira.
- **SC-004, menos de 1 minuto:** 0,57 s de relógio.
- **SC-002, sem gasto:** o `orcamento.json` ficou igual, byte a byte (md5 `089d6280e88d4c70a2489d705cd933e9` antes e depois).
- **Pares cortados:** em nenhuma pergunta a maior nota veio de um par cortado.

**A faixa em que os dois lados se misturam:** vai de 0,583 a 0,641. Fora dela, a separação é completa.

| Pergunta | Tipo | Maior nota | Limiar da LOO | Decisão |
|---|---|---|---|---|
| fora-07 (patinete, resolução do Contran) | fora do escopo | 0,583 | 0,627 | recusada, certo |
| par-10 (racha: crime ou multa) | paráfrase | 0,591 | 0,627 | recusada sem motivo |
| fora-01 (cadeirinha, resolução do Contran) | fora do escopo | 0,613 | 0,587 | passou, devia recusar |
| vs-01 (que lei deu a redação atual ao art. 305) | vários saltos | 0,641 | 0,645 | recusada sem motivo |

As duas que erram são as que mudam o próprio limiar ao sair da conta. Isso é esperado da LOO perto da fronteira, e é o número que o produto teria com uma pergunta nova.
- **fora-01:** sem ela, o Youden das outras 68 desce para 0,587, logo abaixo da nota dela (0,613), e ela passa.
- **vs-01:** sem ela, o limiar sobe para 0,645, logo acima da nota dela (0,641), e ela é recusada.

## T015 — sem gasto e sem rede

- **SC-002, sem gasto:** a última mudança do `orcamento.json` é a `7d29538` (2026-12-27, as notas do reranker do R5). O md5 segue `089d6280e88d4c70a2489d705cd933e9`, e o `rag-trilha orcamento` mostra US$ 0,57 de US$ 2,00, com US$ 1,43 livres.
- **SC-006, testes sem rede:** a suíte inteira passa (791 testes), com a trava do `conftest.py` recusando conexão fora do loopback. Os testes do `gate` usam notas e conjunto simulados, e falham se a chave for revelada.
- **Nenhuma chave** na rodada do gate nem na configuração (busca por `sk-or`).
- **Nada ligado:** nenhum processo do `rag-trilha` rodando.
