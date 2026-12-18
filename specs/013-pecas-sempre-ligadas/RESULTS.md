# Resultados: E12 — Custo das peças sempre ligadas do produto

> Rascunho em construção: as seções entram tarefa a tarefa (T013, T021, T025) e o fechamento é a T026.

## Keycloak (US1)

Medido em 2026-12-18, na máquina local (Apple M1, Docker Desktop com 8 CPUs e 4 GB), com o Keycloak 26.8.3 em modo de produção otimizado (`kc.sh build` + `start --optimized`), banco no Postgres 18.6 local e o realm do produto (clients `produto-web` e `medicao`, papéis `usuario` e `admin`). Dados brutos em [`medidas/keycloak-1024.json`](medidas/keycloak-1024.json), [`keycloak-768.json`](medidas/keycloak-768.json) e [`keycloak-512.json`](medidas/keycloak-512.json).

| Limite do contêiner | Partidas até o 1º token (s) | Mediana | Repouso (5 min sem uso) | Pico na carga leve | Logins | Resultado |
|---|---|---|---|---|---|---|
| 1.024 MB | 8,14 / 6,51 / 6,82 | 6,8 s | 543 MB | 577 MB | 120, 0 falhas | concluída |
| 768 MB | 7,65 / 5,68 / 5,87 | 5,9 s | 519 MB | 551 MB | 120, 0 falhas | concluída |
| 512 MB | 24,43 / 5,59 / 5,98 | 6,0 s | 511 MB | — | morreu no 1º segundo | **falhou: OOMKilled (código 137)**, nas duas tentativas |

Carga leve (research R5): 1 login por segundo durante 120 s, com uma renovação por login e o JWKS a cada 10 s. É uma hipótese generosa para a premissa de 1.000 consultas por dia, porque a leitura pública não passa pelo Keycloak.

**Leitura:**
- **O menor limite que funciona é 768 MB**, com cerca de 40% de folga sobre o pico medido (551 MB). Com 512 MB, o Keycloak parte e fica de pé em repouso, encostado no limite, mas o primeiro login sob carga leva o processo a ser morto pelo kernel.
- **A memória acompanha o limite:** 543 MB com 1.024 e 519 MB com 768. A JVM dimensiona o heap como fração do limite (70%), então "quanto ele usa" sem limite não diz nada. O número útil é o menor limite com folga.
- **Bem abaixo do guia oficial:** a referência de dimensionamento cita cerca de 1.250 MB por pod (research R2, parcial), mas para alta disponibilidade e 10.000 sessões em cache. Na escala do produto, 768 MB bastam.
- **Partida a frio de 6 a 7 s** até o primeiro token, sem o tempo de baixar a imagem. Em escala até zero, o primeiro login depois de um período ocioso esperaria isso, mais o tempo de o Cloud Run subir a instância (não medido aqui). É o argumento para a instância mínima.
- A primeira partida com 512 MB levou 24,4 s: um ponto fora da curva, provavelmente pressão de memória durante a inicialização. Ele aparece só nesse limite.

**Achados de configuração:**
- O `defaultRole` de um realm importado só funciona se o papel composto estiver declarado em `roles.realm`. Sem isso, a conta comum não recebia `usuario`.
- O Keycloak acrescenta `offline_access` e `uma_authorization` a toda conta, e avisa que a opção *Full scope allowed* do client está obsoleta. Nenhum dos dois afeta a medida; para o produto, vale desligar o *full scope* e limitar os papéis no token.

## Base e pergunta 6 (US2)

Medido em 2026-12-18 sobre a base real do E9 (carga `5c0ea465`, 2010 a 2025, transformação pandas, 10.837 documentos) copiada para o Postgres 18.6 local. Dados em [`medidas/base-e9.json`](medidas/base-e9.json), [`conferencia.json`](medidas/conferencia.json), [`tamanho.json`](medidas/tamanho.json), [`latencia.json`](medidas/latencia.json) e [`explain-pergunta6.txt`](medidas/explain-pergunta6.txt).

**Conferência (SC-004):** 10 empresas sorteadas × 2022 a 2024, todas as colunas de `resultados` e `documentos`: 1.080 campos, **todos idênticos** ao DuckDB do E9.

**Tamanho (depois de `VACUUM ANALYZE`):**

| Tabela | Linhas | Dados | Índices | Total |
|---|---|---|---|---|
| `documentos` | 10.837 | 2,38 MB | 0,34 MB | 2,76 MB |
| `resultados` | 10.831 | 2,15 MB | 0,34 MB | 2,52 MB |
| `motivos` | 20.235 | 1,69 MB | 0,30 MB | 2,03 MB |
| `empresas` | 1.227 | 0,25 MB | 0,05 MB | 0,34 MB |
| outras 5 | 1.319 | — | — | 0,43 MB |
| **Base** | **44.449** | **6,6 MB** | **1,2 MB** | **8,1 MB** |

O banco `produto` inteiro ocupa 16 MB, e o banco `keycloak`, 14,3 MB.

**A estimativa do bloco 3 errou por cerca de 50 vezes.** Ela supunha perto de 1 milhão de linhas e centenas de MB, contando "empresas × anos × dezenas de contas", como se cada conta virasse uma linha. Mas o E9 não guarda as linhas das demonstrações: guarda **uma linha por empresa e ano** com os 14 valores escolhidos e os 8 indicadores. Os 180 MB de zips brutos ficam fora do banco (no produto, no armazenamento de objetos, bloco 2). A lição: **estime o formato do dado guardado, não o da fonte.**

**Latência da pergunta 6:** 7 consultas por pedido (empresa, nomes anteriores, documentos, resultados, motivos, premissas e séries anuais), 20 empresas (as 10 maiores receitas de 2024 e 10 sorteadas entre as que têm motivo de vazio), 10 aquecimentos, 200 execuções, conexão aberta.

| p50 | p95 | p99 | Máximo | Cache frio (Postgres reiniciado) |
|---|---|---|---|---|
| 2,5 ms | **4,7 ms** | 6,7 ms | 9,9 ms | 16,9 ms |

Todas as consultas usam índice (chave primária ou `(codigo_cvm, ano)`), com tempo de execução no servidor abaixo de 0,05 ms cada. O resto é ida e volta entre cliente e banco: sete consultas em sequência. **A meta de 300 ms tem folga de cerca de 60 vezes.** No Cloud SQL, cada ida e volta passa pela rede (não medido aqui); mesmo a 2 ms por consulta, seriam cerca de 15 ms por pedido. Se um dia isso pesar, as sete consultas viram uma ou duas.
