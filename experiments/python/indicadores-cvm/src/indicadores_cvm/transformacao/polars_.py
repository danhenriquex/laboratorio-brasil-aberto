"""Forma `polars`: lê os CSVs da CVM com polars e calcula de forma vetorizada (E11, research.md R2 a R6).

As regras são as da forma pandas (E9, R7 a R9), escritas como expressões sobre todas as empresas e anos de uma vez:

- leitura em latin-1, com as aspas como texto, tudo como texto (R3);
- escolha do documento, cadastro repetido e empresa sem cadastro por ordenações explícitas, sem depender da ordem das
  linhas (R5);
- valores em `Decimal(38,10)` exato, multiplicados pela escala e arredondados a centavos meio para cima, para longe do
  zero, em aritmética inteira: o polars arredonda meio para o par (R4);
- indicadores em `Float64`, com as operações e a ordem do R9 do E9, a partir dos centavos (inteiro ÷ 100, que dá o
  mesmo double do `float(Decimal)` da forma pandas enquanto os centavos couberem em 2⁵³);
- gravação no DuckDB pela DDL comum, por Parquet, porque o DuckDB só lê quadros do polars com o pyarrow instalado.

As verificações rodam depois, como etapa da carga (`verificacoes.verificar(destino, "polars")`), como na forma pandas.
"""

from __future__ import annotations

import tempfile
from decimal import Decimal
from pathlib import Path

import duckdb
import polars as pl

from indicadores_cvm import catalogo
from indicadores_cvm.entradas import sem_acentos
from indicadores_cvm.fonte_cvm import INDICE
from indicadores_cvm.transformacao.tabelas import (
    COLUNAS_CADASTRO,
    CONTAS_USADAS,
    DDL,
    ESCALAS,
    GRUPOS,
    INDICADORES,
    PENULTIMO,
    TIPOS,
    ULTIMO,
    VALORES,
)

_ESPACOS = " \t\n\r\f\v"
_DATA_ISO = r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
_COLUNAS_DEMONSTRACAO = [
    "CD_CVM", "DT_REFER", "VERSAO", "MOEDA", "ESCALA_MOEDA", "ORDEM_EXERC", "CD_CONTA", "DS_CONTA", "VL_CONTA",
]
_DOCUMENTO = ["CD_CVM", "DT_REFER", "VERSAO"]
_CENTAVO = 10**8  # um centavo em unidades de 10⁻¹⁰


# --- texto, datas e números ---


def ler(caminho: Path, colunas: list[str] | None = None) -> pl.DataFrame:
    """Um CSV da CVM, tudo como texto; campo vazio é texto vazio, como na forma pandas."""
    return pl.read_csv(
        caminho, separator=";", encoding="latin-1", quote_char=None, infer_schema=False, columns=colunas,
        empty_string_is_null=False,
    )


def ler_cadastro(caminho: Path) -> pl.DataFrame:
    """Só as colunas permitidas (E9 R11): as do responsável, de contato e de endereço nem chegam à memória."""
    return ler(caminho, COLUNAS_CADASTRO).select(COLUNAS_CADASTRO)


def _aparar(coluna: str | pl.Expr) -> pl.Expr:
    """Tira só os espaços ASCII das pontas, como as outras formas."""
    expressao = pl.col(coluna) if isinstance(coluna, str) else coluna
    return expressao.str.strip_chars(_ESPACOS)


def _ou_nulo(coluna: str) -> pl.Expr:
    aparado = _aparar(coluna)
    return pl.when(aparado == "").then(None).otherwise(aparado)


def _data(coluna: str) -> pl.Expr:
    """Data AAAA-MM-DD válida, ou nulo (a mesma regra das outras formas)."""
    texto = pl.col(coluna)
    return pl.when(texto.str.contains(_DATA_ISO)).then(texto.str.to_date("%Y-%m-%d", strict=False))


def _digitos(coluna: str) -> pl.Expr:
    return pl.col(coluna).str.replace_all(r"[^0-9]", "")


def em_centavos(valor: pl.Expr) -> pl.Expr:
    """Um `Decimal(38,10)` arredondado a centavos, meio para cima, para longe do zero, em `Decimal(38,2)` (R4)."""
    return _de_centavos(_centavos(valor))


def _centavos(valor: pl.Expr) -> pl.Expr:
    """Os centavos inteiros (`Int128`) de um `Decimal(38,10)`: sinal × ((|n| + ½ centavo) // centavo)."""
    n = valor.cast(pl.Decimal(38, 10)).to_physical()
    return n.sign() * ((n.abs() + _CENTAVO // 2) // _CENTAVO)


def _de_centavos(centavos: pl.Expr) -> pl.Expr:
    """Centavos inteiros de volta a `Decimal(38,2)`, sem arredondar: o produto por 0,01 é exato."""
    return (centavos.cast(pl.Decimal(38, 0)) * pl.lit(Decimal("0.01"), pl.Decimal(38, 2))).cast(pl.Decimal(38, 2))


def _real(centavos: pl.Expr) -> pl.Expr:
    """O double do valor em reais, como o `float(Decimal)` da forma pandas."""
    return centavos.cast(pl.Float64) / 100.0


# --- leitura ---


def ler_indices(brutos: dict[int, Path]) -> pl.DataFrame:
    partes = [ler(pasta / INDICE.format(ano=ano)).with_columns(ANO_ARQUIVO=pl.lit(ano, pl.Int32))
              for ano, pasta in sorted(brutos.items())]
    indices = pl.concat(partes, how="diagonal")
    return indices.with_columns(
        DATA=_data("DT_REFER"),
        VERSAO_N=pl.col("VERSAO").cast(pl.Int32),
        ID_ORDENAVEL=pl.col("ID_DOC").str.zfill(20),
    ).with_columns(ANO=pl.coalesce(pl.col("DATA").dt.year().cast(pl.Int32), pl.col("ANO_ARQUIVO")))


def ler_demonstracoes(brutos: dict[int, Path]) -> tuple[pl.DataFrame, pl.DataFrame]:
    """As linhas das contas usadas, sem as linhas idênticas, e as chaves de todo documento com alguma linha."""
    partes, com_linhas = [], []
    for ano, pasta in sorted(brutos.items()):
        for grupo in GRUPOS:
            for tipo in TIPOS:
                caminho = pasta / f"dfp_cia_aberta_{grupo}_{tipo}_{ano}.csv"
                if not caminho.exists():
                    continue
                linhas = ler(caminho, _COLUNAS_DEMONSTRACAO)
                com_linhas.append(linhas.select(_DOCUMENTO).unique())
                partes.append(
                    linhas.filter(pl.col("CD_CONTA").is_in(CONTAS_USADAS))
                    .with_columns(GRUPO=pl.lit(grupo), TIPO=pl.lit(tipo))
                )
    vazio = pl.DataFrame(schema=dict.fromkeys(_DOCUMENTO, pl.String))
    demonstracoes = pl.concat(partes).unique() if partes else vazio
    return demonstracoes, (pl.concat(com_linhas).unique() if com_linhas else vazio)


# --- documentos ---


def escolher_documentos(indices: pl.DataFrame) -> pl.DataFrame:
    """Um por empresa e ano: maior DT_REFER, VERSAO, DT_RECEB e ID_DOC, nesta ordem (E9 R7; E11 R5)."""
    return indices.sort(
        ["CD_CVM", "ANO", "DT_REFER", "VERSAO_N", "DT_RECEB", "ID_ORDENAVEL"],
        descending=[False, False, True, True, True, True],
    ).unique(["CD_CVM", "ANO"], keep="first", maintain_order=True)


def _por_documento(demonstracoes: pl.DataFrame) -> pl.DataFrame:
    """Por documento: a demonstração usada e, nas linhas dela, formato, moedas, escala e conta repetida."""
    tipo = (
        demonstracoes.group_by(_DOCUMENTO)
        .agg(DRE_CON=((pl.col("TIPO") == "con") & (pl.col("GRUPO") == "DRE")).any())
        .with_columns(TIPO_USADO=pl.when(pl.col("DRE_CON")).then(pl.lit("con")).otherwise(pl.lit("ind")))
        .drop("DRE_CON")
    )
    escolhidas = demonstracoes.join(tipo, on=_DOCUMENTO).filter(pl.col("TIPO") == pl.col("TIPO_USADO"))
    ultimo = pl.col("ORDEM_EXERC") == ULTIMO
    resumo = escolhidas.group_by(_DOCUMENTO).agg(
        TEM_ATIVO_CIRCULANTE=(ultimo & (pl.col("GRUPO") == "BPA") & (pl.col("CD_CONTA") == "1.01")
                              & (_aparar("DS_CONTA") == "Ativo Circulante")).any(),
        TEM_INTERMEDIACAO=(ultimo & (pl.col("GRUPO") == "DRE") & (pl.col("CD_CONTA") == "3.01")
                           & pl.col("DS_CONTA").str.contains("Intermediação Financeira", literal=True)).any(),
        TEM_SEGURADORAS=(ultimo & (pl.col("GRUPO") == "DRE") & (pl.col("CD_CONTA") == "3.01")
                         & pl.col("DS_CONTA").str.contains("Seguradoras", literal=True)).any(),
        OUTRA_MOEDA=(pl.col("MOEDA") != "REAL").any(),
        ESCALAS=pl.col("ESCALA_MOEDA").unique(),
    )
    repetidas = (
        escolhidas.with_columns(VALOR=pl.col("VL_CONTA").str.to_decimal(scale=10))
        .group_by([*_DOCUMENTO, "GRUPO", "ORDEM_EXERC", "CD_CONTA"])
        .agg(VALORES_DISTINTOS=pl.col("VALOR").n_unique(), ILEGIVEL=pl.col("VALOR").is_null().any())
        .group_by(_DOCUMENTO)
        .agg(REPETIDA=(pl.col("VALORES_DISTINTOS") > 1).any(), ILEGIVEL=pl.col("ILEGIVEL").any())
    )
    return tipo.join(resumo, on=_DOCUMENTO, how="left").join(repetidas, on=_DOCUMENTO, how="left")


def montar_documentos(indices: pl.DataFrame, demonstracoes: pl.DataFrame, com_linhas: pl.DataFrame) -> pl.DataFrame:
    """A tabela `documentos`, com a situação e o motivo, e as colunas de trabalho do cálculo."""
    resumo = _por_documento(demonstracoes)
    com_linhas = com_linhas.with_columns(COM_LINHAS=pl.lit(True))
    docs = indices.join(com_linhas, on=_DOCUMENTO, how="left").join(resumo, on=_DOCUMENTO, how="left")
    # `str.to_decimal` devolve nulo, em silêncio, para um número ilegível ou vazio. A forma pandas para a
    # transformação nesse caso (`Decimal(valor)`), nos documentos escolhidos; esta forma para também.
    ilegiveis = docs.filter(pl.col("ILEGIVEL").fill_null(False)).height
    if ilegiveis:
        raise ValueError(f"valor que não é número numa conta usada, em {ilegiveis} documento(s)")
    com = pl.col("COM_LINHAS").fill_null(False)
    tipo = pl.col("TIPO_USADO").fill_null("ind")
    uma_escala = pl.col("ESCALAS").list.len() == 1
    escala = pl.when(com & uma_escala & pl.col("ESCALAS").list.first().is_in(list(ESCALAS))).then(
        pl.col("ESCALAS").list.first()
    )
    formato = (
        pl.when(pl.col("TEM_ATIVO_CIRCULANTE").fill_null(False)).then(pl.lit("geral"))
        .when(pl.col("TEM_INTERMEDIACAO").fill_null(False)).then(pl.lit("instituicao_financeira"))
        .when(pl.col("TEM_SEGURADORAS").fill_null(False)).then(pl.lit("seguradora"))
        .otherwise(pl.lit("outro"))
    )
    docs = docs.with_columns(
        TIPO_USADO=tipo,
        demonstracao=pl.when(com).then(tipo.replace_strict(TIPOS)),
        formato=pl.when(com).then(formato),
        escala_original=escala,
    )
    motivo = (
        pl.when(~com).then(pl.lit("sem-demonstracoes"))
        .when(pl.col("DATA").is_null()).then(pl.lit("data-invalida"))
        .when(pl.col("OUTRA_MOEDA").fill_null(False)).then(pl.lit("moeda-diferente-do-real"))
        .when(pl.col("escala_original").is_null()).then(pl.lit("escala-desconhecida"))
        .when(pl.col("REPETIDA").fill_null(False)).then(pl.lit("conta-repetida-com-valores-diferentes"))
    )
    return docs.with_columns(motivo=motivo).with_columns(
        situacao=pl.when(pl.col("motivo").is_null()).then(pl.lit("entregue")).otherwise(pl.lit("fora_do_padrao")),
        codigo_cvm=pl.col("CD_CVM"),
        ano=pl.col("ANO"),
        data_fim_exercicio=pl.col("DATA"),
        versao=pl.col("VERSAO_N"),
        id_documento=_ou_nulo("ID_DOC"),
        data_entrega=_data("DT_RECEB"),
        link_documento=_ou_nulo("LINK_DOC"),
    )


COLUNAS_DOCUMENTOS = [
    "codigo_cvm", "ano", "data_fim_exercicio", "versao", "id_documento", "data_entrega", "link_documento",
    "demonstracao", "formato", "escala_original", "situacao", "motivo",
]


# --- cálculo vetorizado (R6) ---


def _coluna_da_conta(grupo: str, ordem: str, conta: str) -> str:
    return f"{grupo}|{ordem}|{conta}"


def _contas_largas(demonstracoes: pl.DataFrame, entregues: pl.DataFrame) -> pl.DataFrame:
    """Uma linha por documento entregue, uma coluna por conta usada, com o `Decimal(38,10)` lido (sem escala)."""
    linhas = (
        demonstracoes.join(entregues.select([*_DOCUMENTO, "TIPO_USADO"]), on=_DOCUMENTO)
        .filter(pl.col("TIPO") == pl.col("TIPO_USADO"))
        .with_columns(
            CONTA=pl.concat_str(["GRUPO", "ORDEM_EXERC", "CD_CONTA"], separator="|"),
            VALOR=pl.col("VL_CONTA").str.to_decimal(scale=10),
        )
        .unique([*_DOCUMENTO, "CONTA"])  # sem conta repetida com valores diferentes, a repetição tem o mesmo valor
    )
    largas = linhas.pivot(on="CONTA", index=_DOCUMENTO, values="VALOR")
    precisas = {
        _coluna_da_conta(t.demonstracao, PENULTIMO if v.coluna_da_cvm == PENULTIMO else ULTIMO, t.conta)
        for v in catalogo.VALORES for d in TIPOS.values() for t in v.termos(d)
    }
    faltam = [pl.lit(None, pl.Decimal(38, 10)).alias(c) for c in sorted(precisas - set(largas.columns))]
    return entregues.join(largas, on=_DOCUMENTO, how="left").with_columns(faltam)


def _valor_da_demonstracao(definicao, demonstracao: str) -> tuple[pl.Expr, pl.Expr, pl.Expr]:
    """Soma com sinal dos termos presentes (`Decimal(38,10)`), se há algum termo e se falta algum."""
    ordem = PENULTIMO if definicao.coluna_da_cvm == PENULTIMO else ULTIMO
    termos = [(pl.col(_coluna_da_conta(t.demonstracao, ordem, t.conta)), t.sinal) for t in definicao.termos(demonstracao)]
    zero = pl.lit(0).cast(pl.Decimal(38, 10))
    soma = zero
    for coluna, sinal in termos:
        parcela = coluna.fill_null(zero)
        soma = soma + parcela if sinal == 1 else soma - parcela
    presentes = pl.sum_horizontal([c.is_not_null().cast(pl.Int32) for c, _ in termos])
    return soma, presentes > 0, presentes < len(termos)


def _por_demonstracao(expressoes: dict[str, pl.Expr]) -> pl.Expr:
    return pl.when(pl.col("demonstracao") == "consolidada").then(expressoes["consolidada"]).otherwise(
        expressoes["individual"]
    )


def calcular(contas: pl.DataFrame) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    """`resultados`, `motivos` e `premissas_aplicadas` dos documentos entregues, todos de uma vez."""
    geral = pl.col("formato") == "geral"
    fator = pl.col("escala_original").replace_strict({k: int(v) for k, v in ESCALAS.items()}, return_dtype=pl.Int64)

    centavos, motivos_valor, premissas = {}, {}, {}
    for definicao in catalogo.VALORES:
        partes = {d: _valor_da_demonstracao(definicao, d) for d in TIPOS.values()}
        soma = _por_demonstracao({d: p[0] for d, p in partes.items()})
        algum = _por_demonstracao({d: p[1] for d, p in partes.items()})
        falta = _por_demonstracao({d: p[2] for d, p in partes.items()})
        aplica = pl.lit(True) if definicao.vale_em_todos_os_formatos else geral
        exato = soma * fator.cast(pl.Decimal(38, 0))
        centavos[definicao.id] = pl.when(aplica & algum).then(_centavos(exato))
        motivos_valor[definicao.id] = (
            pl.when(~aplica).then(pl.lit("nao-se-aplica-ao-formato")).when(~algum).then(pl.lit("conta-ausente"))
        )
        premissas[definicao.id] = pl.when(aplica & algum & falta).then(pl.lit("soma-parcial"))

    quadro = contas.with_columns(
        [c.alias(f"C|{v}") for v, c in centavos.items()]
        + [m.alias(f"M|{v}") for v, m in motivos_valor.items()]
        + [p.alias(f"P|{v}") for v, p in premissas.items()]
    )
    indicadores = _indicadores(geral)
    quadro = quadro.with_columns(
        [e.alias(i) for i, (e, _) in indicadores.items()]
        + [m.alias(f"M|{i}") for i, (_, m) in indicadores.items()]
        + [_de_centavos(pl.col(f"C|{v}")).alias(v) for v in VALORES]
    )

    resultados = quadro.select(["codigo_cvm", "ano", *VALORES, *INDICADORES])
    campos = [*VALORES, *INDICADORES]
    motivos = (
        quadro.select(["codigo_cvm", "ano", *[f"M|{c}" for c in campos]])
        .unpivot(index=["codigo_cvm", "ano"], variable_name="campo", value_name="motivo")
        .drop_nulls("motivo")
        .with_columns(pl.col("campo").str.strip_prefix("M|"))
    )
    premissas_aplicadas = (
        quadro.select(["codigo_cvm", "ano", *[f"P|{v}" for v in VALORES]])
        .unpivot(index=["codigo_cvm", "ano"], variable_name="campo", value_name="premissa")
        .drop_nulls("premissa")
        .with_columns(pl.col("campo").str.strip_prefix("P|"))
    )
    return resultados, motivos, premissas_aplicadas


def _indicadores(geral: pl.Expr) -> dict[str, tuple[pl.Expr, pl.Expr]]:
    """As fórmulas do R9 do E9, em `Float64`, na mesma ordem de operações; cada uma com o seu motivo."""

    def c(nome: str) -> pl.Expr:
        return pl.col(f"C|{nome}")

    def f(nome: str) -> pl.Expr:
        return _real(c(nome))

    def nulo(*nomes: str) -> pl.Expr:
        return pl.any_horizontal([c(n).is_null() for n in nomes])

    def montar(regras: list[tuple[pl.Expr, str]], valor: pl.Expr) -> tuple[pl.Expr, pl.Expr]:
        motivo = pl.when(~geral).then(pl.lit("nao-se-aplica-ao-formato"))
        for condicao, texto in regras:
            motivo = motivo.when(condicao).then(pl.lit(texto))
        return pl.when(motivo.is_null()).then(valor), motivo

    denominador = "denominador-zero-ou-negativo"
    indicadores = {
        "margem_liquida": montar(
            [(nulo("lucro_liquido", "receita_liquida"), "conta-ausente"), (c("receita_liquida") <= 0, denominador)],
            f("lucro_liquido") / f("receita_liquida"),
        ),
        "margem_bruta": montar(
            [(nulo("resultado_bruto", "receita_liquida"), "conta-ausente"), (c("receita_liquida") <= 0, denominador)],
            f("resultado_bruto") / f("receita_liquida"),
        ),
        "roe": montar(
            [
                (nulo("lucro_controladores", "patrimonio_controladores"), "conta-ausente"),
                (c("patrimonio_controladores_inicio").is_null(), "sem-patrimonio-do-inicio"),
                ((c("patrimonio_controladores_inicio") <= 0) | (c("patrimonio_controladores") <= 0), denominador),
            ],
            f("lucro_controladores") / ((f("patrimonio_controladores_inicio") + f("patrimonio_controladores")) / 2.0),
        ),
        "divida_liquida_sobre_pl": montar(
            [(nulo("divida_bruta", "caixa", "patrimonio_liquido"), "conta-ausente"),
             (c("patrimonio_liquido") <= 0, denominador)],
            (f("divida_bruta") - f("caixa")) / f("patrimonio_liquido"),
        ),
        "liquidez_corrente": montar(
            [(nulo("ativo_circulante", "passivo_circulante"), "conta-ausente"),
             (c("passivo_circulante") <= 0, denominador)],
            f("ativo_circulante") / f("passivo_circulante"),
        ),
        "crescimento_receita": montar(
            [(nulo("receita_liquida", "receita_anterior"), "conta-ausente"),
             (c("receita_anterior") <= 0, "base-negativa-ou-zero")],
            f("receita_liquida") / f("receita_anterior") - 1.0,
        ),
        "crescimento_lucro": montar(
            [(nulo("lucro_liquido", "lucro_anterior"), "conta-ausente"),
             (c("lucro_anterior") <= 0, "base-negativa-ou-zero")],
            f("lucro_liquido") / f("lucro_anterior") - 1.0,
        ),
        "giro_do_ativo": montar(
            [(nulo("receita_liquida", "ativo_total"), "conta-ausente"), (c("ativo_total") <= 0, denominador)],
            f("receita_liquida") / f("ativo_total"),
        ),
    }
    faltam = set(INDICADORES) - set(indicadores)
    if faltam:
        raise NotImplementedError(f"indicadores do catálogo sem fórmula na forma polars: {sorted(faltam)}")
    return {i: indicadores[i] for i in INDICADORES}


# --- empresas ---


def montar_empresas(cadastro: Path, indices: pl.DataFrame, codigos: pl.Series) -> tuple[pl.DataFrame, pl.DataFrame]:
    ordem = ["CD_CVM", "CNPJ_CIA", "DENOM_SOCIAL", "DENOM_COMERC", "SIT", "DT_REG", "DT_CANCEL", "SETOR_ATIV"]
    tabela = (
        ler_cadastro(cadastro)
        .with_columns(CD_CVM=_aparar("CD_CVM").str.zfill(6))
        .sort(ordem)
        .unique("CD_CVM", keep="first", maintain_order=True)
    )
    codigos_df = pl.DataFrame({"CD_CVM": codigos.unique().sort()})

    nomes = (
        indices.with_columns(NOME=_aparar("DENOM_CIA"))
        .group_by(["CD_CVM", "NOME"])
        .agg(primeiro_ano=pl.col("ANO").min(), ultimo_ano=pl.col("ANO").max())
        .join(codigos_df, on="CD_CVM")
        .sort(["CD_CVM", "primeiro_ano", "NOME"])
    )
    mais_recente = (
        indices.sort(["CD_CVM", "ANO", "DT_REFER", "VERSAO_N", "DT_RECEB", "ID_ORDENAVEL"])
        .unique("CD_CVM", keep="last", maintain_order=True)
        .select(CD_CVM="CD_CVM", CNPJ_RECENTE="CNPJ_CIA", NOME_RECENTE="DENOM_CIA")
    )
    no_cadastro = pl.col("DENOM_SOCIAL").is_not_null()
    empresas = (
        codigos_df.join(tabela, on="CD_CVM", how="left")
        .join(mais_recente, on="CD_CVM", how="left")
        .with_columns(
            codigo_cvm=pl.col("CD_CVM"),
            cnpj=pl.when(no_cadastro).then(_digitos("CNPJ_CIA")).otherwise(_digitos("CNPJ_RECENTE")),
            nome=pl.when(no_cadastro).then(_aparar("DENOM_SOCIAL")).otherwise(_aparar("NOME_RECENTE")),
            nome_comercial=pl.when(no_cadastro).then(_ou_nulo("DENOM_COMERC")),
            situacao=pl.when(no_cadastro & (_aparar("SIT") != "")).then(_aparar("SIT")).otherwise(
                pl.lit("DESCONHECIDA")
            ),
            data_registro=pl.when(no_cadastro).then(_data("DT_REG")),
            data_cancelamento=pl.when(no_cadastro).then(_data("DT_CANCEL")),
            setor=pl.when(no_cadastro).then(_ou_nulo("SETOR_ATIV")),
        )
    )
    anteriores = nomes.group_by("CD_CVM", maintain_order=True).agg(ANTERIORES=pl.col("NOME"))
    empresas = empresas.join(anteriores, on="CD_CVM", how="left").sort("codigo_cvm")
    # A busca passa pela mesma normalização Unicode das consultas (`sem_acentos`), em Python: são poucas linhas
    # (uma por empresa), e reescrever o NFKD em expressões arriscaria divergir das rotas de busca.
    busca = [
        "|".join(dict.fromkeys(sem_acentos(t) for t in [nome, comercial, *(anteriores or [])] if t))
        for nome, comercial, anteriores in empresas.select("nome", "nome_comercial", "ANTERIORES").iter_rows()
    ]
    empresas = empresas.with_columns(busca=pl.Series(busca, dtype=pl.String)).select(
        "codigo_cvm", "cnpj", "nome", "nome_comercial", "situacao", "data_registro", "data_cancelamento", "setor",
        "busca",
    )
    nomes_anteriores = nomes.select(codigo_cvm="CD_CVM", nome="NOME", primeiro_ano="primeiro_ano",
                                    ultimo_ano="ultimo_ano")
    return empresas, nomes_anteriores


# --- escrita ---


def _gravar(conexao, pasta: Path, tabela: str, quadro: pl.DataFrame) -> None:
    if quadro.is_empty():
        return
    caminho = pasta / f"{tabela}.parquet"
    quadro.write_parquet(caminho)
    colunas = ", ".join(f'"{c}"' for c in quadro.columns)
    conexao.execute(f"insert into {tabela} ({colunas}) select {colunas} from read_parquet(?)", [str(caminho)])


def transformar(brutos: dict[int, Path], cadastro: Path, destino: Path) -> list:
    """Escreve as tabelas finais em `destino`; as verificações rodam depois, como etapa da carga."""
    todos_os_indices = ler_indices(brutos)
    demonstracoes, com_linhas = ler_demonstracoes(brutos)
    documentos = montar_documentos(escolher_documentos(todos_os_indices), demonstracoes, com_linhas)

    entregues = documentos.filter(pl.col("situacao") == "entregue")
    resultados, motivos, premissas = calcular(_contas_largas(demonstracoes, entregues))
    empresas, nomes_anteriores = montar_empresas(cadastro, todos_os_indices, documentos["codigo_cvm"])

    tabelas = {
        "empresas": empresas,
        "nomes_anteriores": nomes_anteriores,
        "documentos": documentos.select(COLUNAS_DOCUMENTOS).sort(["codigo_cvm", "ano"]),
        "resultados": resultados.sort(["codigo_cvm", "ano"]),
        "motivos": motivos.sort(["codigo_cvm", "ano", "campo"]),
        "premissas_aplicadas": premissas.sort(["codigo_cvm", "ano", "campo"]),
    }
    with tempfile.TemporaryDirectory(prefix="polars-", dir=destino.parent) as trabalho, \
            duckdb.connect(str(destino)) as conexao:
        conexao.execute(DDL)
        for nome, quadro in tabelas.items():
            _gravar(conexao, Path(trabalho), nome, quadro)
    return []
