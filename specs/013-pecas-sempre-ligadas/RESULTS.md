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
