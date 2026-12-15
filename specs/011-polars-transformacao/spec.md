# Feature Specification: E11 — Terceira forma de transformar os dados da CVM (polars)

**Feature Branch**: `011-polars-transformacao`

**Created**: 2026-12-15

**Status**: Draft

**Input**: User description: nenhuma além do comando. Contexto e decisões do usuário em 2026-12-15:
1. Depois do E9, um experimento curto com polars, como estudo de engenharia de dados: as regras do E9 numa terceira forma, medida contra pandas e dbt na mesma base, com tempo, memória e linhas das regras, em 1 a 2 sessões. Está anotado em `docs/roteiro.md`, em "Experimentos futuros de engenharia de dados".
2. A terceira forma entra **no próprio serviço do E9**, escolhida por configuração, como as outras duas, e não num experimento separado. Assim, ela reaproveita a carga, as fixtures, os casos de referência, o teste de paridade, as verificações nos dados e o script de medição, e a comparação fica justa.

A spec foi escrita a partir do E9 (`specs/010-indicadores-cvm/`):
- **RESULTS.md do E9:** as duas formas deram bases idênticas em 16 anos. Com 2 anos, a forma de código geral foi quase duas vezes mais rápida. Com 16 anos, o tempo empatou, mas a forma declarativa usou 3,7 vezes a memória e teve um ciclo de teste muito mais lento.
- **ADR 0005:** a transformação do produto é código Python com as verificações nos dados como consultas. A forma de código geral foi escolhida sem medir uma biblioteca de tabelas em colunas, com execução em paralelo e plano de consulta otimizado antes de rodar. Este experimento preenche essa lacuna.

**Pergunta do experimento**: uma biblioteca de tabelas em colunas, com execução em paralelo e avaliação adiada (polars), transforma os arquivos da CVM nos mesmos indicadores mais depressa, com menos memória ou com regras mais curtas do que as duas formas do E9? E isso basta para mudar a decisão da ADR 0005? A resposta vem de medição, com os mesmos casos de referência e a mesma base, e não de impressão.

**Timebox**: 2 sessões curtas. Se o prazo apertar, sai primeiro o indicador novo nas três formas (US3); a pergunta continua respondida pelas US1 e US2. O corte fica registrado no `RESULTS.md`.

**Implementação**: dentro do serviço do E9, como terceira forma de transformar. As rotas, o contrato e as respostas do E9 não mudam, exceto se a US3 entrar. As convenções da ADR 0001 continuam valendo.

## User Scenarios & Testing *(mandatory)*

Os atores são os mesmos do E9: o operador (o desenvolvedor), que escolhe a forma de transformar e carrega os anos, e os consumidores do serviço, que não devem perceber qual forma construiu a base. Quem lê o resultado é o desenvolvedor, na fase de arquitetura do produto (ADR 0004 e ADR 0005).

### User Story 1 - A terceira forma constrói a mesma base (Priority: P1)

Como operador, escolho a terceira forma por configuração, carrego os anos e o serviço responde exatamente como com as outras duas: os mesmos valores, indicadores, motivos, premissas, documentos escolhidos e resultados das verificações nos dados.

**Why this priority**: sem base idêntica, nenhuma medição compara a mesma coisa. É a condição para a pergunta do experimento.

**Independent Test**: construir a base das fixtures com as três formas e comparar tabela a tabela, linha a linha. Depois, subir o serviço com a terceira forma e conferir as respostas de indicadores de uma empresa contra as das outras formas.

**Acceptance Scenarios**:

1. **Given** as fixtures do E9 (casos reais e sintéticos), **When** a base é construída com a terceira forma, **Then** ela é idêntica às das outras duas em todas as tabelas, inclusive nos indicadores, idênticos bit a bit.
2. **Given** o serviço configurado com a terceira forma, **When** o operador pede uma carga, **Then** a carga passa pelas mesmas etapas (download, extração, transformação, verificação, troca) e termina como com as outras formas, e o estado da base diz qual forma a construiu.
3. **Given** os casos que o E9 aprendeu com os dados reais (empates de data e versão, aspas soltas no texto, escalas misturadas, linhas repetidas, conta repetida com valores diferentes, ano sem demonstrações, plano de contas de bancos), **When** a terceira forma os transforma, **Then** o resultado segue as mesmas regras explícitas e não depende da ordem das linhas.
4. **Given** uma base construída pela terceira forma com uma violação de severidade erro (por exemplo, uma linha duplicada), **When** as verificações rodam, **Then** a troca é barrada e a base anterior continua servindo, como nas outras formas.

---

### User Story 2 - Medir as três formas com a mesma régua (Priority: P1)

Como desenvolvedor, rodo a medição e recebo, para cada forma, o tempo de transformação e de verificação, a memória máxima e o tamanho das regras, com 2 anos e com os 16 anos reais (2010 a 2025), e a confirmação de que as três bases são idênticas.

**Why this priority**: é a resposta à pergunta. Sem números, não há o que mudar ou confirmar na ADR 0005.

**Independent Test**: rodar a medição com as fixtures e conferir que o resultado traz as três formas, os campos de cada uma e a paridade. Depois, rodar com os arquivos reais.

**Acceptance Scenarios**:

1. **Given** os arquivos reais de 2023 e 2024 e de 2010 a 2025, **When** a medição roda com três repetições, **Then** o resultado registra, por forma, a mediana do tempo de cada etapa e da memória máxima, o ambiente (máquina e versões) e se as três bases são idênticas.
2. **Given** as regras de cada forma, **When** o tamanho é contado, **Then** a contagem segue a mesma regra do E9 (sem comentários, docstrings nem linhas vazias; fora da conta o catálogo e o código comum).
3. **Given** uma base da terceira forma diferente das outras, **When** a medição compara, **Then** lista as diferenças e não declara resultado de desempenho para uma base errada.

---

### User Story 3 - O esforço de um indicador novo nas três formas (Priority: P3)

Como desenvolvedor, acrescento um indicador novo às três formas e registro quantos arquivos e linhas cada uma pediu, como o E9 fez com a margem bruta nas duas primeiras.

**Why this priority**: completa a comparação com uma medida de manutenção, mas a pergunta já é respondida sem ela. É a primeira a sair se o prazo apertar.

**Independent Test**: com o indicador novo nas três formas, a paridade continua valendo, os casos de referência têm o valor à mão, e o registro traz arquivos e linhas por forma.

**Acceptance Scenarios**:

1. **Given** um indicador novo definido no catálogo, com fórmula e motivo para vazio, **When** ele é acrescentado às três formas, **Then** as três bases continuam idênticas, e o indicador aparece no contrato e nas respostas com fórmula e motivo.
2. **Given** a mudança feita, **When** o esforço é registrado, **Then** constam, por forma, os arquivos tocados e as linhas mudadas.

---

### Edge Cases

- **Números exatos:** os valores-base são exatos em reais e os indicadores são calculados nas mesmas operações e na mesma ordem das outras formas. Se a terceira forma não conseguir manter os valores exatos ou o resultado bit a bit, isso é um resultado do experimento, registrado com o caso que diverge, e não algo a contornar arredondando.
- **Ordem das linhas:** com execução em paralelo, a ordem de leitura e de agrupamento não é garantida. Toda escolha (documento, nome de empresa sem cadastro, linha de cadastro repetida) usa as regras explícitas do E9.
- **Leitura literal:** aspas são texto, campos vazios são texto vazio, e só as colunas permitidas do cadastro são lidas, sem as colunas de pessoa.
- **Memória:** a medição conta a memória máxima de todo o trabalho da forma, inclusive de execuções em paralelo e de subprocessos, como no E9.
- **Falha da terceira forma:** se ela não terminar (dado que não sabe ler), a carga falha com a mesma mensagem fixa das outras formas e a base anterior continua.
- **Forma desconhecida na configuração:** o serviço recusa subir e diz quais formas existem.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O serviço MUST oferecer uma terceira forma de transformar, escolhida pela mesma configuração das outras duas, que constrói a mesma base, com as mesmas tabelas e colunas.
- **FR-002**: A terceira forma MUST aplicar as mesmas regras explícitas do E9 (escolha de documento, formato, escala, linhas repetidas, comparativo do mesmo documento, motivos e premissas), lendo do mesmo catálogo de valores e indicadores.
- **FR-003**: A terceira forma MUST produzir valores-base exatos e indicadores idênticos bit a bit aos das outras formas, em todas as empresas e anos dos casos de referência e da carga real de 2010 a 2025.
- **FR-004**: O teste de paridade MUST comparar as três formas entre si nas fixtures e nos casos sintéticos, e a suíte MUST continuar rodando sem rede.
- **FR-005**: As verificações nos dados MUST rodar sobre a base da terceira forma, com a mesma lista, as mesmas severidades e o mesmo efeito na carga (erro barra a troca; aviso registra).
- **FR-006**: O estado da base, o registro da carga e as métricas MUST identificar a terceira forma, como já identificam as outras duas.
- **FR-007**: A medição MUST registrar, para as três formas, a mediana de três repetições do tempo de transformação e de verificação e da memória máxima, com 2 anos e com os 16 anos reais, além do ambiente e da paridade.
- **FR-008**: A medição MUST contar o tamanho das regras de cada forma com a mesma regra do E9.
- **FR-009**: O leitor dos arquivos na terceira forma MUST ler só as colunas permitidas do cadastro e tratar aspas como texto, como as outras formas.
- **FR-010**: Se a US3 entrar, o indicador novo MUST estar nas três formas, no catálogo, no contrato e nos casos de referência com o valor calculado à mão, e o esforço MUST ser registrado por forma.
- **FR-011**: O resultado MUST dizer se a ADR 0005 se mantém ou muda, com os números que justificam, sem declarar vencedor antes das medições.

### Key Entities

- **Forma de transformar:** o caminho que vai dos arquivos brutos à base. Agora são três; só uma fica ligada de cada vez.
- **Medição:** para cada forma e conjunto de anos, os tempos por etapa, a memória máxima, o tamanho das regras, o ambiente e a paridade.
- **Base:** as mesmas tabelas do E9 (empresas, nomes anteriores, documentos, resultados, motivos, premissas aplicadas, arquivos, verificações e construção).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: As três formas produzem bases idênticas em 100% das tabelas, linhas e valores, nas fixtures, nos casos sintéticos e na carga real de 2010 a 2025.
- **SC-002**: O tempo de transformação, o tempo de verificação e a memória máxima de cada uma das três formas ficam registrados, com 2 anos e com 16 anos, como mediana de três repetições na mesma máquina.
- **SC-003**: O tamanho das regras das três formas fica registrado com a mesma regra de contagem.
- **SC-004**: Com a terceira forma ligada, 95% das consultas de indicadores de uma empresa em 10 anos continuam respondendo em menos de meio segundo, sem o E2.
- **SC-005**: A suíte de testes passa inteira com a rede bloqueada, com as três formas.
- **SC-006**: O `RESULTS.md` responde à pergunta com os números das três formas e registra se a ADR 0005 se mantém ou foi revista.
- **SC-007** (se a US3 entrar): o esforço do indicador novo fica registrado em arquivos e linhas para cada forma, com as três bases idênticas depois da mudança.

## Assumptions

- Os arquivos reais de 2010 a 2025 e o cadastro, baixados no fechamento do E9, podem ser reaproveitados. Se não estiverem no disco, a medição baixa o que faltar.
- A medição roda na mesma máquina do E9 (macOS arm64, 8 CPUs), para que os números das duas primeiras formas sirvam de referência. As três formas são medidas de novo na mesma rodada, para não comparar números de dias diferentes.
- As rotas, o contrato e as respostas do E9 não mudam com a terceira forma. Só mudam se a US3 acrescentar um indicador.
- A forma padrão do serviço continua a do E9, a menos que o resultado e a ADR digam outra coisa.
- A busca, a comparação com o E2, as cargas e a operação são as do E9 e não são retestadas além do que a suíte já cobre.
- A fonte (CVM, portal de dados abertos) já tem ficha e catálogo atualizados no E9. Este experimento não consulta outra fonte.
- Não há dado pessoal novo: a terceira forma lê o cadastro com a mesma lista de colunas permitidas.
