# Feature Specification: E12 — Custo das peças sempre ligadas do produto

**Feature Branch**: `013-pecas-sempre-ligadas`

**Created**: 2026-12-18

**Status**: Draft

**Input**: User description: "E12 — Medição do custo das peças sempre ligadas do produto. Pergunta: quanto custa manter ligados o provedor de identidade (Keycloak, ADR 0007) e o banco relacional (Postgres) do produto, e isso cabe nos créditos de avaliação do GCP? Contexto: fase de arquitetura do produto (docs/arquitetura-produto.md, bloco 3). A estimativa de guardanapo mostrou que o custo vem do que fica ligado o tempo todo, não do tráfego (premissa: 1.000 consultas por dia, menos de 1 pedido por segundo no pico). O que medir: (1) memória em repouso e sob uso leve e tempo de partida a frio do provedor de identidade, com um realm, um client, os papéis usuario e admin e um login completo; (2) tamanho real no banco relacional da base de indicadores da CVM com 16 anos (2010 a 2025), como a do E9, incluindo índices, e o p95 da consulta da pergunta 6 contra a meta de 300 ms do bloco 2; (3) com essas medidas, o custo mensal estimado de cada peça na calculadora oficial do GCP, comparado com os créditos de avaliação (valor e prazo a confirmar na documentação oficial). Fora de escopo: deploy, nuvem, infraestrutura como código (ADR 0004: medição local, nada de produção). Timebox: 1 dia. Entrega: RESULTS.md com as medidas, as premissas e a resposta, atualizando o bloco 3 de docs/arquitetura-produto.md e o diário de system design."

**Pergunta do experimento**: quanto custa por mês manter ligados o provedor de identidade escolhido na ADR 0007 e o banco relacional do produto, dimensionados pelo que eles consomem de fato, e esse custo cabe nos créditos de avaliação do GCP pelo prazo deles? E a consulta da pergunta 6, lendo do banco relacional, cumpre a meta de latência do bloco 2?

**Timebox**: 1 dia. Se o prazo apertar, a medição sob uso leve do provedor de identidade (US1, cenário 3) sai primeiro; a medição em repouso e a partida a frio bastam para dimensionar. O corte fica registrado no `RESULTS.md`.

**Natureza**: experimento de medição, sem serviço novo nem contrato. Tudo roda na máquina local. Nada é implantado, nenhum recurso de nuvem é criado e nenhuma infraestrutura como código é escrita (ADR 0004; Constituição X). O que vai para o produto são os números e as premissas.

## User Scenarios & Testing *(mandatory)*

O ator é o arquiteto do produto (o desenvolvedor), que precisa fechar o bloco 3 de `docs/arquitetura-produto.md` com números medidos em vez de suposições, para decidir o dimensionamento das peças e se o desenho cabe no orçamento.

### User Story 1 - Consumo do provedor de identidade (Priority: P1)

Como arquiteto, quero saber quanta memória o provedor de identidade usa em repouso e com uso leve, e quanto tempo ele leva para ficar pronto a partir do zero, com a configuração que o produto vai ter (um realm, um client, os papéis `usuario` e `admin` e uma conta de teste), para escolher o tamanho da instância e decidir se ele pode escalar até zero ou precisa ficar sempre ligado.

**Why this priority**: a estimativa apontou o provedor de identidade como a peça provavelmente mais cara, e é a que tem menos informação. Sem esse número, o custo do bloco 3 é chute.

**Independent Test**: subir o provedor com a configuração do produto, fazer um login completo e ler as medidas registradas: memória em repouso, memória depois do uso leve e tempo até ficar pronto, cada uma com o método e a data.

**Acceptance Scenarios**:

1. **Given** o provedor de identidade parado, **When** ele é iniciado do zero com a configuração do produto, **Then** fica registrado o tempo até ele aceitar o primeiro login, em pelo menos 3 partidas, com a mediana.
2. **Given** o provedor pronto e sem uso por alguns minutos, **When** a memória é lida, **Then** fica registrado o consumo em repouso.
3. **Given** o provedor pronto, **When** recebe uma carga leve compatível com a premissa de tráfego (logins e validações de token espaçados, com um pico de 10 vezes a média), **Then** fica registrado o consumo máximo e se algum login falhou.
4. **Given** um login completo de uma conta com o papel `admin`, **When** o token emitido é lido, **Then** ele traz os papéis esperados, provando que a configuração medida é a do produto (ADR 0007).

---

### User Story 2 - Tamanho da base e latência da pergunta 6 no banco relacional (Priority: P1)

Como arquiteto, quero a base de indicadores da CVM de 16 anos (2010 a 2025), com o mesmo conteúdo da base do E9, carregada no banco relacional que o produto vai usar, para saber o tamanho real com os índices e se a consulta da pergunta 6 cumpre a meta de p95 abaixo de 300 ms.

**Why this priority**: o tamanho da base define a menor instância possível do banco, que é a outra peça sempre ligada. A latência valida um requisito já decidido (bloco 2) antes de existir o produto.

**Independent Test**: carregar a base, ler o tamanho total (dados e índices) e rodar a consulta da pergunta 6 para um conjunto de empresas, registrando o p95.

**Acceptance Scenarios**:

1. **Given** os arquivos da CVM de 2010 a 2025, **When** a base é carregada no banco relacional, **Then** fica registrado o tamanho em disco das tabelas, o dos índices e o total, junto com o número de linhas de cada tabela.
2. **Given** a base carregada, **When** os valores de um conjunto de empresas e anos são comparados com a base do E9, **Then** são idênticos, provando que a carga medida é a mesma base.
3. **Given** a base carregada, **When** a consulta da pergunta 6 (indicadores de uma empresa num período, com a Selic e o IPCA do ano) é repetida para empresas variadas, **Then** fica registrado o p95 e se ele fica abaixo de 300 ms.
4. **Given** a consulta da pergunta 6, **When** o plano de execução é inspecionado, **Then** fica registrado quais índices ela usa, e a falta de um índice necessário é anotada.

---

### User Story 3 - Custo mensal e cabimento nos créditos (Priority: P2)

Como arquiteto, quero o custo mensal estimado de cada peça sempre ligada no GCP, dimensionada pelas medidas das histórias anteriores, comparado com os créditos de avaliação, para saber por quantos meses o produto roda nos créditos e qual peça domina o custo.

**Why this priority**: é a resposta à pergunta do experimento, mas depende das duas medidas anteriores.

**Independent Test**: conferir que cada valor da tabela de custo aponta para a calculadora ou para a página de preços oficial, com a data, a região e a configuração usada.

**Acceptance Scenarios**:

1. **Given** as medidas de US1 e US2, **When** cada peça é dimensionada, **Then** fica registrada a menor configuração que comporta a medida com folga, e o porquê da folga escolhida.
2. **Given** as configurações escolhidas, **When** os preços são consultados na fonte oficial, **Then** fica registrado o custo mensal de cada peça, com a região, a data da consulta e o grau de verificação (Constituição III).
3. **Given** o valor e o prazo dos créditos de avaliação, conferidos na documentação oficial, **When** o custo mensal total é comparado com eles, **Then** fica registrado por quantos meses o produto cabe nos créditos e qual peça mais pesa.
4. **Given** pelo menos uma alternativa para a peça mais cara (por exemplo, rodar numa máquina virtual em vez de um serviço sempre ligado, ou dividir uma instância entre as duas peças), **When** ela é estimada com o mesmo método, **Then** a diferença de custo e o que se perde (operação, disponibilidade) ficam registrados.

### Edge Cases

- A partida a frio do provedor de identidade varia muito entre execuções: registrar todas as partidas, não só a mediana, e a configuração de memória usada.
- O consumo de memória depende do limite dado ao processo: registrar o limite usado e o consumo observado, sem confundir memória reservada com memória usada.
- A máquina local não é a da nuvem: o tempo de partida e a latência locais são indício, não garantia. O `RESULTS.md` diz isso e não extrapola sem margem.
- A CVM regrava os zips dos anos recentes: registrar a data e o identificador da versão dos arquivos usados, para a carga ser reproduzível.
- Preços variam por região e mudam com o tempo: cada valor sai com a região e a data; um preço que não puder ser conferido na fonte oficial fica marcado "não verificado".
- Os créditos de avaliação podem ter regras que excluem algum serviço: se a documentação oficial disser isso, o cálculo considera.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O experimento MUST medir, para o provedor de identidade configurado como na ADR 0007 (um realm, um client, papéis `usuario` e `admin`), o tempo até ficar pronto em pelo menos 3 partidas do zero, a memória em repouso e a memória máxima sob carga leve.
- **FR-002**: A carga leve MUST seguir a premissa de tráfego do bloco 3 (1.000 consultas por dia e pico de 10 vezes a média), com logins e validações de token, e registrar falhas.
- **FR-003**: O experimento MUST carregar no banco relacional a base de indicadores da CVM de 2010 a 2025, com o mesmo conteúdo da base do E9, e conferir uma amostra de valores contra ela.
- **FR-004**: O experimento MUST medir o tamanho em disco da base (tabelas, índices e total) e o número de linhas de cada tabela.
- **FR-005**: O experimento MUST medir o p95 da consulta da pergunta 6 para um conjunto de empresas variado e comparar com a meta de 300 ms, e registrar o plano de execução da consulta.
- **FR-006**: O experimento MUST estimar o custo mensal de cada peça sempre ligada a partir das medidas, com preços da fonte oficial do GCP, região, data e grau de verificação.
- **FR-007**: O experimento MUST conferir na documentação oficial o valor e o prazo dos créditos de avaliação e calcular por quantos meses o custo cabe neles.
- **FR-008**: O experimento MUST estimar pelo menos uma alternativa para a peça mais cara, com a diferença de custo e o que se perde.
- **FR-009**: Toda medida MUST sair com o método, a data, a configuração da máquina local e o número de repetições, para ser reproduzível.
- **FR-010**: O experimento MUST NOT implantar nada, criar recurso de nuvem nem escrever infraestrutura como código (ADR 0004).
- **FR-011**: Ao fechar, o experimento MUST atualizar o bloco 3 de `docs/arquitetura-produto.md` com as medidas e o diário de `docs/system-design.md` com a lição, ligando ao conceito de system design.
- **FR-012**: Testes automatizados do experimento, se houver, MUST NOT chamar a CVM nem qualquer serviço real (Constituição IV); a carga real e as medições são verificações manuais registradas com data.

### Key Entities

- **Medida**: o que foi medido (memória, tempo, tamanho, latência), o valor, a unidade, o método, a data, a configuração e o número de repetições.
- **Peça sempre ligada**: um componente que consome recurso mesmo sem tráfego (provedor de identidade, banco relacional), com a configuração dimensionada e o custo mensal.
- **Preço**: valor por unidade de um recurso no GCP, com a região, a data da consulta, a fonte e o grau de verificação.
- **Créditos de avaliação**: valor, prazo e restrições, conferidos na documentação oficial.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: O bloco 3 de `docs/arquitetura-produto.md` passa a ter, em vez de suposições, o tamanho real da base, a memória e a partida do provedor de identidade e o custo mensal de cada peça sempre ligada.
- **SC-002**: A pergunta do experimento é respondida com um número: quantos meses o produto cabe nos créditos de avaliação, e qual peça responde pela maior parte do custo.
- **SC-003**: O p95 da consulta da pergunta 6 é medido em pelo menos 100 execuções sobre pelo menos 10 empresas, e o resultado diz se cumpre a meta de 300 ms.
- **SC-004**: 100% dos valores da amostra conferida entre a base carregada e a base do E9 são idênticos.
- **SC-005**: Cada preço usado tem fonte oficial, região e data, ou está marcado como não verificado; nenhum número de custo fica sem procedência.
- **SC-006**: Outra pessoa consegue repetir as medidas seguindo o `RESULTS.md`, com resultados na mesma ordem de grandeza.

## Assumptions

- A premissa de tráfego é a do bloco 3: 1.000 consultas por dia, com pico de 10 vezes a média.
- A região de referência para os preços é uma região do GCP no Brasil (São Paulo); se a calculadora mostrar diferença grande para uma região dos EUA, as duas são registradas.
- A base do E9 é a referência de conteúdo: mesmas regras e mesmos 16 anos. As regras de transformação não mudam neste experimento.
- A Selic e o IPCA da consulta da pergunta 6 entram como tabela pequena no mesmo banco; buscar essas séries no Banco Central não faz parte da medição.
- Rodar as peças localmente em contêineres para medir é medição de laboratório, não imagem para implantação (Constituição X): nada é publicado em registro de imagens nem implantado.
- A medida local é indício do consumo na nuvem: a memória e o tamanho da base se transferem bem; o tempo de partida e a latência, com margem.
- O provedor de identidade e o banco são os da ADR 0007 e da direção do produto (ADR 0004); comparar alternativas de produto não é objetivo, só a alternativa de custo da US3.
