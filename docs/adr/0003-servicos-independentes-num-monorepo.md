# ADR 0003: Serviços independentes num monorepo

- **Status:** aceita. A menção a `services/` na regra 2 foi substituída pela [ADR 0004](0004-laboratorio-e-produto-em-repositorios-separados.md): nenhum experimento se gradua dentro deste repositório.
- **Data:** 2026-12-13
- **Experimento de origem:** E1 a E3, que já seguiam este modelo sem registro, e E5 (`specs/008-simulador-credito/`), o primeiro serviço que chama outro pela rede.

## Contexto
A decisão de arquitetura do laboratório nunca foi registrada como tal. Ela estava implícita em dois princípios da constituição: o VI ("entre serviços de linguagens diferentes, compartilha-se o contrato, nunca o código"; "cada serviço é dono dos seus dados") e o X (um repositório único com serviços em pastas separadas, e "separar em serviço exige uma razão").

O que existe hoje:
- **Localidades do IBGE** em quatro linguagens (E1 em Python, E4 em Java, E7 em Go e E8 em Rust), todas com o mesmo contrato em `contracts/` e a mesma suíte de caixa-preta;
- **Séries do Banco Central** (E2) e **proposições da Câmara** (E3), em Python;
- cada serviço é um processo próprio, com porta própria (8000, 8002 e 8003 nos serviços Python), configuração com prefixo próprio, cache em memória próprio e o próprio `/health` e `/metrics`;
- nenhum serviço importa código de outro. Os três serviços Python copiam e adaptam cache, erros, correlação, registro e métricas, e o `RESULTS.md` do E3 mediu essa duplicação.

O E5 traz o primeiro caso de comunicação entre serviços: o simulador de crédito, em Java, vai pedir a Selic e as taxas médias de mercado ao serviço de séries do E2, em Python. Isso torna a escolha concreta: num monólito, seria uma chamada de função; com serviços, é uma chamada pela rede, que pode falhar.

## Decisão
1. **Como o código roda:** cada domínio é um **serviço independente**, com processo, configuração, dados e cache próprios. É uma versão pequena e local de microsserviços: sem orquestrador, sem fila e sem deploy separado, até haver necessidade comprovada (princípio X).
2. **Onde o código é guardado:** num **monorepo**. Serviços em `experiments/<linguagem>/` e, se se graduarem, em `services/`; contratos em `contracts/`; especificações em `specs/`.
3. **Fronteira entre serviços:** o contrato OpenAPI em `contracts/`. Um serviço só conversa com outro pela rede, seguindo o contrato publicado, e nunca importa código de outro serviço, nem da mesma linguagem.
4. **Dono dos dados:** cada fonte tem um serviço dono. Um serviço que precisa do dado de outro pede ao dono, e não à fonte diretamente. No E5, as taxas do Banco Central vêm do serviço de séries, que ganha as séries novas no seu catálogo.
5. **Chamada entre serviços é chamada externa:** vale o princípio V como para uma fonte pública: prazo, erro de domínio, cópia guardada com validade, cópia vencida em caso de falha e identificador de correlação repassado.
6. **Código comum:** compartilhar código entre serviços da mesma linguagem, por meio de uma biblioteca, é uma decisão separada, para uma ADR própria (pendência do E3). Ela não muda a regra 3: uma biblioteca comum é dependência de todos, não um atalho para um serviço chamar outro.

## Alternativas consideradas
- **Monólito:** um processo com todos os domínios. Descartado porque o laboratório compara linguagens com o mesmo contrato (E1, E4, E7 e E8), o que um processo único não permite, e porque a falha de uma fonte (IBGE, Banco Central, Câmara) passaria a afetar o mesmo processo das outras.
- **Monólito modular só para os serviços Python:** um app com módulos `localidades`, `series` e `proposicoes`, com fronteiras explícitas. Teria menos código duplicado e um só cache, `/health` e `/metrics`. Fica como alternativa a revisitar: os serviços Python têm fontes e ciclos de dados diferentes, e o isolamento de falha ainda não foi testado na prática, porque nada roda de forma contínua.
- **Um repositório por serviço (polyrepo):** isolaria os serviços também no código, mas separaria o contrato dos serviços que o implementam. Mudanças que tocam a spec, o contrato e o código deixariam de caber num PR, e a constituição, as ADRs e os templates teriam de ser copiados.

## Consequências
- **Fica mais fácil:**
  - reimplementar um serviço em outra linguagem com a mesma régua;
  - isolar a falha de uma fonte;
  - mudar a spec, o contrato e o código num só PR.
- **Fica mais difícil:**
  - **código duplicado** entre serviços da mesma linguagem (cache, erros, correlação, registro, métricas);
  - **chamadas entre serviços com custo de rede:** latência, falha parcial e versões de contrato. O E5 é o primeiro a pagar esse custo;
  - **subir mais de um processo** quando um serviço depende de outro, mesmo localmente.
- **A revisitar:**
  - a biblioteca comum Python, em ADR própria, antes do próximo serviço Python (E6);
  - o monólito modular para os serviços Python, se o isolamento de falha não se mostrar necessário;
  - como subir serviços dependentes juntos (por exemplo, o E5 com o E2), sem infraestrutura nova antes de haver necessidade.

O material didático sobre estes conceitos fica em [`docs/system-design.md`](../system-design.md).
