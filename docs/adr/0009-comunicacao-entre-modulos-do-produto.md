# ADR 0009: Módulos conversam por interface pública síncrona, com fronteira verificada no código e no banco

- **Status:** aceita (2026-12-18)
- **Data:** 2026-12-18
- **Experimento de origem:** nenhum. Vem da fase de arquitetura do produto (`docs/arquitetura-produto.md`, bloco 5). Fecha a pendência da [ADR 0004](0004-laboratorio-e-produto-em-repositorios-separados.md) sobre a chamada E5 → E2 e completa a [ADR 0008](0008-fronteira-dos-modulos-do-produto.md).

## Contexto
A ADR 0008 dividiu o produto em módulos por domínio, cada um com o seu schema. Faltava definir duas coisas: como um módulo usa o outro (o caso concreto do 1º corte é `empresas` precisando das séries anuais de Selic e IPCA de `economia`) e como garantir que a fronteira não se apague com o tempo. Num monólito, nada impede um `import` do interior de outro módulo ou um `SELECT` no schema alheio. A fronteira só existe se alguma coisa a verifica.

No laboratório, essa conversa era HTTP entre serviços (E9 → E2, E5 → E2). No monólito, ela vira chamada de função no mesmo processo.

## Decisão
1. **Interface pública por módulo.** Cada módulo expõe um único ponto de entrada (`<modulo>/api.py`). Ele recebe e devolve DTOs imutáveis (dataclasses congeladas) com procedência (`fonte`, `conferido_em`). Modelos do ORM, sessões e tabelas não atravessam a fronteira. A interface é de granularidade grossa, uma chamada por pergunta de negócio (`series_anuais(inicio, fim)`), e não um CRUD.
2. **Comunicação síncrona.** Quem precisa de um dado chama a função e espera a resposta. Eventos de domínio **não entram agora**. Só entram quando houver uma **reação real**: um módulo que precisa agir porque algo aconteceu em outro, sem que o primeiro deva saber disso. Exemplo futuro: avisar quem acompanha uma empresa quando sai uma demonstração nova. Quando entrarem, entram com *outbox* transacional numa tabela do Postgres, sem broker novo (Constituição X).
3. **Verificação no código:** o import-linter, no CI, proíbe importar qualquer coisa de outro módulo que não seja o seu `api`. `plataforma` não importa nenhum módulo de domínio.
4. **Verificação no banco:** cada módulo usa um **papel próprio do Postgres**, com permissão apenas no seu schema. `empresas` não consegue ler `economia.*`, mesmo que alguém escreva o SQL. As migrações rodam com um papel dono separado; a aplicação nunca usa o dono.
5. **Falha de dependência:** se a chamada a outro módulo falhar, quem chamou responde com o que tem e marca o que faltou (degradação graciosa), como no E9 quando o E2 estava fora.

## Consequências
- **Positivas:**
  - a fronteira é verificada por duas camadas independentes, então uma violação quebra o CI ou falha em execução, e não vira dívida silenciosa;
  - extrair um módulo para um serviço, se um dia houver motivo nomeado (ADR 0004), troca a implementação da interface por um cliente HTTP sem mudar quem chama;
  - menor privilégio no banco: uma falha de injeção em um módulo não alcança os dados dos outros.
- **Negativas:**
  - um papel e uma string de conexão por módulo (ou `SET ROLE` por módulo num pool comum) e mais grants nas migrações;
  - sem JOIN entre módulos, a composição é feita em memória. Na pergunta 6 são 16 linhas de séries, custo desprezível; num cruzamento grande, seria preciso uma cópia local (projeção) alimentada por evento, e aí a regra 2 se aplica.
- **Fica para depois:** formato da *outbox* e do consumidor, quando a primeira reação real aparecer.

## Conceito para estudar
- **Interface publicada (facade) e DTO:** a fronteira é um contrato, e o contrato não expõe a representação interna.
- **Acoplamento temporal contra acoplamento de conhecimento:** a chamada síncrona exige que o outro módulo responda agora (temporal); o evento exige que ninguém saiba quem reage (conhecimento). No mesmo processo, o acoplamento temporal custa quase nada, por isso síncrono é o padrão.
- **Falácias da computação distribuída:** chamar uma função não é chamar a rede. Ao extrair um módulo, latência, falha parcial e versão do contrato passam a existir.
- **Menor privilégio (*least privilege*) e defesa em profundidade:** duas verificações independentes, uma no build e outra em execução.
- **Outbox transacional:** gravar o evento na mesma transação do dado, para não perder nem duplicar a notícia. Reservado para quando houver reação real.
