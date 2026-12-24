# Verificação real do R3 (2026-12-24)

Rodadas na máquina do R0 (Apple M1, 8 GB). Corpus `1bc08fd5-cf68-4863-a4f6-dfd07874aad1`, conjunto versão 1. Nada no R3 chama a rede.

## T004: a régua não mudou

A comparação passou a fazer o teste pareado com 2.000 e com 4.000 caracteres, e a configuração passou a ler o campo `busca`. A densa do pequeno→grande, que é a referência do R3, tem de dar o mesmo que no R2.

- Comando: `rag-trilha rodar r2-pequeno-grande --so-busca`, que lê o índice guardado no R1, sem vetorizar nada.
- Rodada: `2026-12-24-195147-r2-pequeno-grande`, comparada com a do R2, `2026-12-24-143222-r2-pequeno-grande`.
- Gasto: nenhum. O orçamento seguiu em US$ 0,26 de US$ 2,00.

| | R2 | R3, a mesma configuração |
|---|---|---|
| recall com 2.000 caracteres | 0,754 | 0,754 |
| recall com 4.000 caracteres | 0,939 | 0,939 |
| recall@30 | 1,000 | 1,000 |
| sanções nos 30 | 39/39 | 39/39 |
| latência da busca (p50 / p95) | — | 1,5 ms / 1,6 ms |

- As 59 perguntas empatam nos três testes (recall@30, 2.000 e 4.000 caracteres; p = 1,000), e nenhuma lista mudou.
- O `comparar` mostra o de 2.000 antes do de 4.000.

**Achado:** a rodada já grava `latencia_busca_ms` (p50 e p95) desde o R0. O campo `tempo_busca_ms` que o plano previa seria redundante; a esparsa e a híbrida usam o que existe. O modelo de dados, a pesquisa e a T007 foram corrigidos.

**Resultado:** a régua é a mesma. O SC-002 está atendido.
