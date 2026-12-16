# Research: E11 — Terceira forma de transformar (polars)

Graus de verificação, como no E9: **[confirmado]** por execução ou página oficial; **[parcial]** por indício incompleto; **[inferido]** dos dados ou do comportamento; **[não verificado]**.

A sondagem é de 2026-12-15, num ambiente isolado (`uv run --no-project --with polars`), com Python 3.15.3 em macOS arm64 e 8 CPUs.

## R1. Versão e instalação

- **Decisão:** `polars>=2.2,<3` como dependência do serviço do E9.
- **Evidência:** `polars 2.2.0` instalou e rodou no Python 3.15.3 local, com 8 threads no pool padrão **[confirmado por execução]**. As notas de versão e a política de compatibilidade da 2.x não foram lidas **[não verificado]**.
- **Alternativa:** fixar a versão exata. Descartada: o `uv.lock` já fixa, e o limite `<3` protege contra mudança de API.

## R2. Onde a forma entra

- **Decisão:** um módulo `transformacao/polars_.py` com `transformar(brutos, cadastro, destino) -> list[Verificacao]`, a mesma assinatura da forma pandas. O despachante (`transformacao/__init__.py`), a configuração (`INDICADORES_TRANSFORMACAO`), o contrato (enum `transformacao`), o script de medição, o teste de paridade e o `conftest` de integração ganham a terceira forma.
- **Razão:** decisão 2 da spec. A carga, a troca atômica, a tabela `arquivos`, a tabela `construcao`, as rotas e as respostas são as mesmas, e a medição isola só a transformação.
- **Gravação:** a forma escreve no mesmo arquivo DuckDB, com a mesma DDL da forma pandas (tipos `DECIMAL(38,2)`, `DOUBLE`, `DATE`). Os quadros do polars passam ao DuckDB por Arrow, sem cópia linha a linha.

## R3. Leitura dos CSVs (latin-1, aspas como texto)

- **Evidência da sondagem:**
  - `pl.read_csv(..., encoding="latin-1")` lê certo (`Patrimônio Líquido`) **[confirmado por execução]**. Pelo comportamento, a conversão passa pelo codec do Python, com o arquivo inteiro em memória **[inferido]**;
  - `pl.scan_csv` (leitura adiada) só aceita `utf8` e `utf8-lossy`. Com `utf8`, um arquivo latin-1 dá `invalid utf-8 sequence`; com `utf8-lossy`, os acentos viram `�` **[confirmado por execução]**;
  - `quote_char=None` lê `"Senior Notes" Reestruturados` como texto **[confirmado por execução]**;
  - `infer_schema=False` deixa tudo como texto, como o `dtype=str` da forma pandas e o `all_varchar` do dbt.
- **Decisão:** ler cada arquivo com `read_csv(encoding="latin-1", quote_char=None, infer_schema=False, separator=";")` e, no cadastro, `columns=` com a lista permitida. Daí em diante, o trabalho é adiado (`.lazy()`): filtro das contas usadas, junções, agregações e cálculo num plano só, executado no fim.
- **Razão:** é a forma mais simples de ler certo (Constituição X). A leitura adiada direto do arquivo, com o filtro empurrado para a leitura, exigiria converter os arquivos para UTF-8 antes, no disco ou na extração.
- **Alternativa registrada, a medir se sobrar tempo:** converter para UTF-8 em fluxo numa pasta de trabalho e usar `scan_csv` com o filtro das contas. Pode ganhar memória nos 16 anos, mas a conversão entra no tempo da transformação. Se for medida, os números vão para o `RESULTS.md`.

## R4. Números exatos e arredondamento

- **Evidência da sondagem:**
  - `str.to_decimal(scale=10)` lê `VL_CONTA` (texto com 10 casas) como `Decimal(38,10)` exato, e o produto pela escala continua exato **[confirmado por execução]**;
  - o cast de `Decimal(38,10)` para `Decimal(38,2)` e o `round(2)` arredondam **meio para o par**: 0,125 → 0,12; 0,135 → 0,14; −0,125 → −0,12 **[confirmado por execução]**;
  - a forma pandas usa `quantize(CENTAVOS, ROUND_HALF_UP)` (0,125 → 0,13), e o DuckDB do dbt arredonda igual.
- **Decisão:** o valor em reais é arredondado **meio para cima, para longe do zero**, explicitamente, em aritmética inteira: o decimal com 10 casas vira um inteiro de 128 bits (× 10¹⁰); os centavos são `sinal × ((|n| + 5 × 10⁷) // 10⁸)`; o resultado volta a `Decimal(38,2)`. Um teste de unidade cobre os empates (0,125; −0,125; 0,135; 1,0049999999) e um caso sintético da paridade tem um valor com empate.
- **Razão:** com o cast direto, as formas divergiriam justamente nos empates, raros mas possíveis com `ESCALA_MOEDA = UNIDADE`. A paridade bit a bit (FR-003) não admite isso.
- **Indicadores:** razões em `Float64`, com as mesmas operações e na mesma ordem do R9 do E9. Em 100 mil pares aleatórios, `a / b` e `(a + b) / 2` do polars deram bit a bit o mesmo resultado do Python **[confirmado por execução]**. A conversão de decimal para `Float64` antes da divisão precisa ser a mesma das outras formas (decimal com 2 casas → double). Isso é conferido pela paridade.

## R5. Determinismo

- **Decisão:** nenhuma escolha depende da ordem de leitura ou de agrupamento, que não é garantida com execução em paralelo:
  - escolha do documento: ordenar por `DT_REFER`, versão, `DT_RECEB` e `ID_DOC` com zeros à esquerda (decrescentes) e ficar com o primeiro de cada empresa e ano;
  - empresa sem cadastro: o índice mais recente pela mesma ordem;
  - cadastro repetido: ordenar pelas colunas permitidas e ficar com a primeira;
  - formato: conjuntos de descrições, como no E9;
  - tabelas finais: ordenadas pela chave antes de gravar.
- **Razão:** foi o teste de paridade que achou a dependência de ordem na forma pandas (E9, "Decisões da implementação"). A terceira forma nasce com as regras explícitas.

## R6. Cálculo vetorizado e catálogo

- **Decisão:** o cálculo é vetorizado, sobre todas as empresas e anos ao mesmo tempo, com expressões geradas do catálogo (`catalogo.py`): uma expressão por valor-base (soma com sinal dos termos presentes, `conta-ausente` sem nenhum, `soma-parcial` com parte), uma por indicador (`when/then` com o motivo) e as premissas. A forma lê o catálogo direto, sem semente nem lista repetida.
- **Razão:** é o jeito do polars e o que a pergunta mede. A forma pandas calcula documento a documento em Python puro; o dbt, em SQL com macros. Uma tradução linha a linha da forma pandas mediria só a leitura.
- **Alternativa:** `map_elements` com a função de cálculo da forma pandas. Descartada: perderia a execução em paralelo e mediria o Python, não o polars.

## R7. Verificações nos dados

- **Decisão:** a terceira forma usa as mesmas consultas SQL da forma pandas (`transformacao/verificacoes.py`), sobre a base gravada. `verificar(destino, forma)` trata `polars` como `pandas`.
- **Razão:** FR-005 pede a mesma lista, as mesmas severidades e o mesmo efeito. As consultas já estão no DuckDB, onde a base está. Reescrevê-las em polars não muda o que se mede e duplicaria regras.

## R8. Medição

- **Decisão:** `scripts/medir_transformacoes.py` passa a medir `pandas`, `dbt` e `polars`, cada construção no seu processo, com a memória máxima do processo (o polars usa threads, não subprocessos). As três bases são comparadas com `comparar.diferencas` duas a duas a partir da pandas. O tamanho das regras conta `polars_.py` com a mesma regra de `linhas_python`, e `verificacoes.py` entra na conta das duas formas que o usam. O ambiente registra a versão do polars e o tamanho do pool de threads.
- **Execução:** a mesma máquina e a mesma rodada para as três formas, com 2023–2024 e 2010–2025, três repetições, reaproveitando os arquivos reais já baixados no E9.

## R9. Testes

- **Decisão:**
  - paridade: `FORMAS = ("pandas", "dbt", "polars")`, com todas as comparações a partir da pandas, incluindo os casos sintéticos, a soma parcial e as aspas soltas;
  - integração: o `conftest` parametriza as três formas, então as rotas e as falhas rodam com o polars também;
  - unidade: um `test_transformacao_polars.py` para o que é próprio da forma: arredondamento dos empates, leitura latin-1 com aspas, colunas permitidas do cadastro e ordem das linhas embaralhada sem mudar o resultado;
  - rede bloqueada, como no E9.

## R10. Indicador novo (US3)

- **Decisão:** `giro_do_ativo = receita_liquida / ativo_total`, em vezes (razão com 2 casas). Vem vazio com ativo total ausente ou ≤ 0, ou com receita ausente, e não se aplica fora do formato geral. Só usa valores-base que já existem. O esforço é contado nas três formas como a margem bruta no E9: arquivos tocados e linhas mudadas, separando a parte comum (catálogo, contrato, testes).
- **Razão:** como a margem bruta, é um indicador simples, que não pede conta nova. A diferença entre as formas aparece só no que cada uma exige além do catálogo.

## R11. Como o resultado mexe na ADR 0005

- **Decisão:** a ADR 0005 ganha uma seção "Revisão no E11", com os números das três formas, em qualquer resultado. Ela só muda de decisão se a terceira forma for melhor em tempo ou memória com 16 anos sem perder em tamanho das regras, esforço do indicador novo e ciclo de teste. Se mudar, o status da ADR registra a revisão e o motivo.
- **Razão:** a constituição pede comparação sem vencedor declarado antes de medir, e a ADR 0005 foi escrita sem medir esta opção.

## Decisões da implementação

- **Passagem ao DuckDB por Parquet (T002):** o DuckDB só lê um quadro do polars, direto ou pela interface de cápsula do Arrow, com o `pyarrow` instalado. Sem ele: `No module named 'pyarrow'` **[confirmado por execução]**. Em vez de acrescentar essa dependência, cada tabela final é escrita em Parquet numa pasta de trabalho e inserida com `insert into … select … from read_parquet(…)`, nas tabelas criadas pela DDL da forma pandas. O `DECIMAL(38,2)` atravessa sem perda. O custo entra no tempo medido da forma.

- **Constantes comuns fora da forma pandas (T009):** a DDL e as listas tiradas do catálogo (`CONTAS_USADAS`, `VALORES`, `INDICADORES`, colunas permitidas do cadastro, escalas) foram para `transformacao/tabelas.py`. `pandas_.py` as importa de lá, sem mudar nada no que faz. Assim a forma polars não importa o pandas, e a memória medida dela não inclui a biblioteca da outra forma **[confirmado: `pandas` fora de `sys.modules` depois de importar `polars_`]**. Na contagem do tamanho das regras (US2), `tabelas.py` entra como parte comum, como `verificacoes.py`.
- **Campo vazio é texto vazio (T009):** no polars 2.2 o parâmetro é `empty_string_is_null=False` (o nome `missing_utf8_is_empty_string` não existe mais), equivalente ao `keep_default_na=False` da forma pandas.
- **Centavos inteiros como base de tudo (T010):** o `Decimal(38,10)` vira inteiro pelo `to_physical()` (`Int128`, × 10¹⁰), e os centavos são `sinal × ((|n| + 5 × 10⁷) // 10⁸)`. Daí saem o `Decimal(38,2)` gravado (centavos × 0,01, produto exato) e o `Float64` dos indicadores (centavos ÷ 100,0). Com os centavos abaixo de 2⁵³ (cerca de 90 trilhões de reais), o inteiro é exato em double e a divisão por 100 é arredondada uma vez só, o que dá o mesmo double do `float(Decimal)` da forma pandas. As comparações `≤ 0` dos motivos também usam os centavos.
- **Busca das empresas em Python (T009):** o campo `busca` passa pela mesma `sem_acentos` (NFKD) das rotas, linha a linha, sobre a tabela pequena de empresas (uma linha por empresa). Reescrever a normalização Unicode em expressões arriscaria divergir das consultas. O cálculo, que é o que a pergunta mede, fica todo em expressões (R6).
- **Verificações fora da transformação (T010):** como na forma pandas, `polars_.transformar` devolve `[]` e a carga roda `verificar(destino, "polars")` como etapa própria (`verificacao_s`). A tarefa previa devolver as verificações de dentro da transformação, mas isso faria a carga verificar duas vezes e somaria o tempo das consultas ao da transformação polars, só nela.
- **Paridade e smoke (T011):** a suíte inteira passa (483 testes, 76 com a forma polars), a paridade bit a bit com a forma pandas passa nos dois anos das fixtures, na soma parcial, nas aspas soltas, nos três casos sintéticos e no empate de meio centavo (Vivara, UNIDADE: …,125 → …,13; …,005 → …,01). Com `--base-exemplo`, `GET /v1/empresas/9512/indicadores?inicio=2023&fim=2024` da forma polars é igual ao da forma pandas, fora os instantes. Nenhum valor precisou de exceção.
- **Unidade do giro do ativo (T015):** a tarefa dizia unidade `vezes`, mas o contrato só aceita `%` e `razao` (`ValorIndicador.unidade`), e o R10 define o indicador como razão com 2 casas. Ficou `razao`, sem mudar o enum do contrato.
- **Número ilegível (convergência, T022):** `str.to_decimal(scale=10)` não é estrito: texto que não é número, ou vazio, vira nulo **[confirmado por execução]**. A forma pandas falha (`Decimal(valor)`) nas linhas das contas usadas dos documentos escolhidos. A forma polars marca essas linhas e, se algum documento escolhido tiver uma, levanta `ValueError` antes do cálculo, com o mesmo efeito na carga (`transformacao-falhou`, base anterior mantida). Com os 16 anos reais, a trava não dispara e a base não muda.
