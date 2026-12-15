"""Forma `pandas`: lê os CSVs da CVM com pandas e calcula em Python (research.md R2, R7–R9; data-model.md).

O pandas lê, filtra as contas usadas e tira as linhas idênticas; o cálculo de cada documento é Python puro, sobre
dicionários pequenos. Os valores são `Decimal` exatos; os indicadores são `float`, nas operações e na ordem do R9,
que a forma dbt repete.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import duckdb
import pandas as pd

from indicadores_cvm import catalogo
from indicadores_cvm.entradas import sem_acentos
from indicadores_cvm.fonte_cvm import INDICE

COLUNAS_CADASTRO = [
    "CNPJ_CIA", "DENOM_SOCIAL", "DENOM_COMERC", "CD_CVM", "SIT", "DT_REG", "DT_CANCEL", "SETOR_ATIV", "CATEG_REG",
]  # lista permitida (R11): nenhuma coluna do responsável, de contato ou de endereço
GRUPOS = ("BPA", "BPP", "DRE")
TIPOS = {"con": "consolidada", "ind": "individual"}
ULTIMO, PENULTIMO = "ÚLTIMO", "PENÚLTIMO"
ESCALAS = {"MIL": Decimal(1000), "UNIDADE": Decimal(1)}
CENTAVOS = Decimal("0.01")
CONTAS_USADAS = sorted({t.conta for v in catalogo.VALORES for d in ("consolidada", "individual") for t in v.termos(d)})
VALORES = [v.id for v in catalogo.VALORES]
INDICADORES = [i.id for i in catalogo.INDICADORES]

DDL = f"""
create or replace table empresas (
    codigo_cvm varchar(6) primary key, cnpj varchar(14), nome varchar, nome_comercial varchar, situacao varchar,
    data_registro date, data_cancelamento date, setor varchar, busca varchar
);
create or replace table nomes_anteriores (codigo_cvm varchar(6), nome varchar, primeiro_ano integer, ultimo_ano integer);
create or replace table documentos (
    codigo_cvm varchar(6), ano integer, data_fim_exercicio date, versao integer, id_documento varchar,
    data_entrega date, link_documento varchar, demonstracao varchar, formato varchar, escala_original varchar,
    situacao varchar, motivo varchar, primary key (codigo_cvm, ano)
);
create or replace table resultados (
    codigo_cvm varchar(6), ano integer,
    {", ".join(f"{v} decimal(38,2)" for v in VALORES)},
    {", ".join(f"{i} double" for i in INDICADORES)},
    primary key (codigo_cvm, ano)
);
create or replace table motivos (codigo_cvm varchar(6), ano integer, campo varchar, motivo varchar);
create or replace table premissas_aplicadas (codigo_cvm varchar(6), ano integer, campo varchar, premissa varchar);
create or replace table verificacoes (teste varchar primary key, severidade varchar, falhas integer);
"""


def _ler(caminho: Path, usecols: list[str] | None = None) -> pd.DataFrame:
    # Aspas são texto: nenhum campo da CVM traz ";", e há descrições como `"Senior Notes" Reestruturados`.
    return pd.read_csv(caminho, sep=";", encoding="latin1", dtype=str, keep_default_na=False, usecols=usecols,
                       quoting=csv.QUOTE_NONE)


_DATA_ISO = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_ESPACOS = " \t\n\r\f\v"


def _data(texto: str) -> date | None:
    """Data AAAA-MM-DD válida, ou None (a forma dbt usa a mesma regra)."""
    if not _DATA_ISO.fullmatch(texto):
        return None
    try:
        return date.fromisoformat(texto)
    except ValueError:
        return None


def _digitos(texto: str) -> str:
    return "".join(c for c in texto if c in "0123456789")


def _aparar(texto: str) -> str:
    """Tira só os espaços ASCII das pontas, como a forma dbt."""
    return texto.strip(_ESPACOS)


def _ou_nulo(texto: str) -> str | None:
    texto = _aparar(texto)
    return texto or None


def _id_ordenavel(texto: str) -> str:
    """O número do documento como texto de 20 dígitos, para desempatar pela ordem numérica."""
    return texto.zfill(20)


# --- leitura ---


def ler_indices(brutos: dict[int, Path]) -> pd.DataFrame:
    partes = []
    for ano, pasta in brutos.items():
        indice = _ler(pasta / INDICE.format(ano=ano))
        indice["ANO_ARQUIVO"] = ano
        partes.append(indice)
    return pd.concat(partes, ignore_index=True)


def ler_demonstracoes(brutos: dict[int, Path]) -> tuple[pd.DataFrame, set[tuple[str, str, str]]]:
    """As linhas das contas usadas, sem as linhas idênticas, e as chaves de todo documento com alguma linha."""
    partes = []
    com_linhas: set[tuple[str, str, str]] = set()
    for ano, pasta in brutos.items():
        for grupo in GRUPOS:
            for tipo in TIPOS:
                caminho = pasta / f"dfp_cia_aberta_{grupo}_{tipo}_{ano}.csv"
                if not caminho.exists():
                    continue
                linhas = _ler(caminho)
                com_linhas.update(zip(linhas["CD_CVM"], linhas["DT_REFER"], linhas["VERSAO"], strict=True))
                linhas = linhas[linhas["CD_CONTA"].isin(CONTAS_USADAS)].copy()
                linhas["GRUPO"], linhas["TIPO"] = grupo, tipo
                partes.append(linhas)
    demonstracoes = pd.concat(partes, ignore_index=True).drop_duplicates()
    return demonstracoes, com_linhas


# --- cálculo por documento ---


@dataclass
class Calculo:
    valores: dict[str, Decimal | None] = field(default_factory=dict)
    indicadores: dict[str, float | None] = field(default_factory=dict)
    motivos: dict[str, str] = field(default_factory=dict)
    premissas: dict[str, list[str]] = field(default_factory=dict)


def _formato(descricoes: dict[tuple[str, str], set[str]]) -> str:
    """Pelas descrições das contas 1.01 e 3.01 (R8). Se uma conta vier com mais de uma descrição, basta uma."""
    if any(_aparar(d) == "Ativo Circulante" for d in descricoes.get(("BPA", "1.01"), ())):
        return "geral"
    receitas = descricoes.get(("DRE", "3.01"), ())
    if any("Intermediação Financeira" in d for d in receitas):
        return "instituicao_financeira"
    if any("Seguradoras" in d for d in receitas):
        return "seguradora"
    return "outro"


def _valor(definicao, demonstracao, contas, fator, calculo: Calculo) -> None:
    ordem = PENULTIMO if definicao.coluna_da_cvm == PENULTIMO else ULTIMO
    termos = definicao.termos(demonstracao)
    presentes = [(t, contas[(t.demonstracao, ordem, t.conta)]) for t in termos if (t.demonstracao, ordem, t.conta) in contas]
    if not presentes:
        calculo.valores[definicao.id] = None
        calculo.motivos[definicao.id] = "conta-ausente"
        return
    soma = sum((t.sinal * valor for t, valor in presentes), Decimal(0))
    calculo.valores[definicao.id] = (soma * fator).quantize(CENTAVOS, rounding=ROUND_HALF_UP)
    if len(presentes) < len(termos):
        calculo.premissas[definicao.id] = ["soma-parcial"]


def _razao(calculo: Calculo, indicador: str, numerador: float, denominador: float) -> None:
    calculo.indicadores[indicador] = numerador / denominador


def _vazio(calculo: Calculo, indicador: str, motivo: str) -> None:
    calculo.indicadores[indicador] = None
    calculo.motivos[indicador] = motivo


def calcular_indicadores(calculo: Calculo) -> None:
    """As fórmulas do R9, em float, nesta ordem de operações."""
    v = calculo.valores

    def f(nome: str) -> float:
        return float(v[nome])

    # margem_liquida = lucro_liquido / receita_liquida
    if v["lucro_liquido"] is None or v["receita_liquida"] is None:
        _vazio(calculo, "margem_liquida", "conta-ausente")
    elif v["receita_liquida"] <= 0:
        _vazio(calculo, "margem_liquida", "denominador-zero-ou-negativo")
    else:
        _razao(calculo, "margem_liquida", f("lucro_liquido"), f("receita_liquida"))

    # margem_bruta = resultado_bruto / receita_liquida
    if v["resultado_bruto"] is None or v["receita_liquida"] is None:
        _vazio(calculo, "margem_bruta", "conta-ausente")
    elif v["receita_liquida"] <= 0:
        _vazio(calculo, "margem_bruta", "denominador-zero-ou-negativo")
    else:
        _razao(calculo, "margem_bruta", f("resultado_bruto"), f("receita_liquida"))

    # roe = lucro_controladores / ((patrimonio_controladores_inicio + patrimonio_controladores) / 2)
    if v["lucro_controladores"] is None or v["patrimonio_controladores"] is None:
        _vazio(calculo, "roe", "conta-ausente")
    elif v["patrimonio_controladores_inicio"] is None:
        _vazio(calculo, "roe", "sem-patrimonio-do-inicio")
    elif v["patrimonio_controladores_inicio"] <= 0 or v["patrimonio_controladores"] <= 0:
        _vazio(calculo, "roe", "denominador-zero-ou-negativo")
    else:
        media = (f("patrimonio_controladores_inicio") + f("patrimonio_controladores")) / 2.0
        _razao(calculo, "roe", f("lucro_controladores"), media)

    # divida_liquida_sobre_pl = (divida_bruta − caixa) / patrimonio_liquido
    if v["divida_bruta"] is None or v["caixa"] is None or v["patrimonio_liquido"] is None:
        _vazio(calculo, "divida_liquida_sobre_pl", "conta-ausente")
    elif v["patrimonio_liquido"] <= 0:
        _vazio(calculo, "divida_liquida_sobre_pl", "denominador-zero-ou-negativo")
    else:
        _razao(calculo, "divida_liquida_sobre_pl", f("divida_bruta") - f("caixa"), f("patrimonio_liquido"))

    # liquidez_corrente = ativo_circulante / passivo_circulante
    if v["ativo_circulante"] is None or v["passivo_circulante"] is None:
        _vazio(calculo, "liquidez_corrente", "conta-ausente")
    elif v["passivo_circulante"] <= 0:
        _vazio(calculo, "liquidez_corrente", "denominador-zero-ou-negativo")
    else:
        _razao(calculo, "liquidez_corrente", f("ativo_circulante"), f("passivo_circulante"))

    # crescimento = atual / anterior − 1
    for indicador, atual, anterior in (
        ("crescimento_receita", "receita_liquida", "receita_anterior"),
        ("crescimento_lucro", "lucro_liquido", "lucro_anterior"),
    ):
        if v[atual] is None or v[anterior] is None:
            _vazio(calculo, indicador, "conta-ausente")
        elif v[anterior] <= 0:
            _vazio(calculo, indicador, "base-negativa-ou-zero")
        else:
            calculo.indicadores[indicador] = f(atual) / f(anterior) - 1.0


def calcular(demonstracao: str, formato: str, contas: dict, fator: Decimal) -> Calculo:
    calculo = Calculo()
    for definicao in catalogo.VALORES:
        if formato != "geral" and not definicao.vale_em_todos_os_formatos:
            calculo.valores[definicao.id] = None
            calculo.motivos[definicao.id] = "nao-se-aplica-ao-formato"
        else:
            _valor(definicao, demonstracao, contas, fator, calculo)
    if formato != "geral":
        for indicador in INDICADORES:
            _vazio(calculo, indicador, "nao-se-aplica-ao-formato")
    else:
        calcular_indicadores(calculo)
    return calculo


# --- documentos ---


def com_ano(indices: pd.DataFrame) -> pd.DataFrame:
    """O ano de cada linha do índice é o de DT_REFER; com a data inválida, o do arquivo."""
    indices = indices.copy()
    indices["DATA"] = indices["DT_REFER"].map(_data)
    indices["ANO"] = [d.year if d is not None else a for d, a in zip(indices["DATA"], indices["ANO_ARQUIVO"], strict=True)]
    indices["VERSAO_N"] = indices["VERSAO"].astype(int)
    indices["ID_ORDENAVEL"] = indices["ID_DOC"].map(_id_ordenavel)
    return indices


def escolher_documentos(indices: pd.DataFrame) -> pd.DataFrame:
    """Um por empresa e ano: o de maior DT_REFER e, nele, o de maior VERSAO (R7).

    No empate (há documentos distintos com a mesma data e versão nos dados reais), o entregue por último e, depois, o
    de maior número: uma regra explícita, que a forma dbt repete, em vez da ordem das linhas no arquivo.
    """
    indices = indices.sort_values(
        ["CD_CVM", "ANO", "DT_REFER", "VERSAO_N", "DT_RECEB", "ID_ORDENAVEL"],
        ascending=[True, True, False, False, False, False],
    )
    return indices.drop_duplicates(["CD_CVM", "ANO"], keep="first")


def _linhas_por_documento(demonstracoes: pd.DataFrame) -> dict[tuple[str, str, str], list[tuple]]:
    colunas = ["CD_CVM", "DT_REFER", "VERSAO", "TIPO", "GRUPO", "ORDEM_EXERC", "CD_CONTA", "DS_CONTA", "VL_CONTA",
               "MOEDA", "ESCALA_MOEDA"]
    por_documento: dict[tuple[str, str, str], list[tuple]] = {}
    for linha in demonstracoes[colunas].itertuples(index=False, name=None):
        por_documento.setdefault(linha[:3], []).append(linha[3:])
    return por_documento


def processar_documento(indice, linhas: list[tuple] | None, com_linhas: bool):
    """Situação, demonstração, formato, escala e cálculo de um documento."""
    documento = {
        "codigo_cvm": indice.CD_CVM,
        "ano": int(indice.ANO),
        "data_fim_exercicio": indice.DATA,
        "versao": int(indice.VERSAO_N),
        "id_documento": _ou_nulo(indice.ID_DOC),
        "data_entrega": _data(indice.DT_RECEB),
        "link_documento": _ou_nulo(indice.LINK_DOC),
        "demonstracao": None,
        "formato": None,
        "escala_original": None,
        "situacao": "fora_do_padrao",
        "motivo": None,
    }
    if not com_linhas:
        documento["motivo"] = "sem-demonstracoes"
        return documento, None
    linhas = linhas or []
    tem_dre_consolidada = any(tipo == "con" and grupo == "DRE" for tipo, grupo, *_ in linhas)
    tipo = "con" if tem_dre_consolidada else "ind"
    escolhidas = [linha for linha in linhas if linha[0] == tipo]
    documento["demonstracao"] = TIPOS[tipo]

    contas: dict[tuple[str, str, str], Decimal] = {}
    descricoes: dict[tuple[str, str], set[str]] = {}
    repetida = False
    moedas, escalas = set(), set()
    for _, grupo, ordem, conta, descricao, valor, moeda, escala in escolhidas:
        chave = (grupo, ordem, conta)
        numero = Decimal(valor)
        if chave in contas and contas[chave] != numero:
            repetida = True
        contas[chave] = numero
        if ordem == ULTIMO:
            descricoes.setdefault((grupo, conta), set()).add(descricao)
        moedas.add(moeda)
        escalas.add(escala)

    documento["formato"] = _formato(descricoes)
    if len(escalas) == 1 and next(iter(escalas)) in ESCALAS:
        documento["escala_original"] = next(iter(escalas))

    if indice.DATA is None:
        documento["motivo"] = "data-invalida"
    elif moedas - {"REAL"}:
        documento["motivo"] = "moeda-diferente-do-real"
    elif documento["escala_original"] is None:
        documento["motivo"] = "escala-desconhecida"
    elif repetida:
        documento["motivo"] = "conta-repetida-com-valores-diferentes"
    if documento["motivo"] is not None:
        return documento, None

    documento["situacao"] = "entregue"
    calculo = calcular(TIPOS[tipo], documento["formato"], contas, ESCALAS[documento["escala_original"]])
    return documento, calculo


# --- empresas ---


def montar_empresas(cadastro: Path, indices: pd.DataFrame, codigos: set[str]) -> tuple[list[dict], list[dict]]:
    tabela = _ler(cadastro, usecols=COLUNAS_CADASTRO)
    tabela["CD_CVM"] = tabela["CD_CVM"].map(_aparar).str.zfill(6)
    # linhas repetidas do mesmo código são iguais nas colunas permitidas (conferido nos dados reais); a ordem só
    # torna a escolha independente da posição no arquivo
    ordem = ["CD_CVM", "CNPJ_CIA", "DENOM_SOCIAL", "DENOM_COMERC", "SIT", "DT_REG", "DT_CANCEL", "SETOR_ATIV"]
    tabela = tabela.sort_values(ordem).drop_duplicates("CD_CVM", keep="first").set_index("CD_CVM")

    nomes = (
        indices.assign(NOME=indices["DENOM_CIA"].map(_aparar))
        .groupby(["CD_CVM", "NOME"], as_index=False)
        .agg(primeiro_ano=("ANO", "min"), ultimo_ano=("ANO", "max"))
        .sort_values(["CD_CVM", "primeiro_ano", "NOME"])
    )
    mais_recente = (
        indices.sort_values(["ANO", "DT_REFER", "VERSAO_N", "DT_RECEB", "ID_ORDENAVEL"])
        .drop_duplicates("CD_CVM", keep="last")
        .set_index("CD_CVM")
    )

    empresas = []
    for codigo in sorted(set(codigos)):
        anteriores = nomes.loc[nomes["CD_CVM"] == codigo, "NOME"].tolist()
        if codigo in tabela.index:
            linha = tabela.loc[codigo]
            empresa = {
                "codigo_cvm": codigo,
                "cnpj": _digitos(linha["CNPJ_CIA"]),
                "nome": _aparar(linha["DENOM_SOCIAL"]),
                "nome_comercial": _ou_nulo(linha["DENOM_COMERC"]),
                "situacao": _aparar(linha["SIT"]) or "DESCONHECIDA",
                "data_registro": _data(linha["DT_REG"]),
                "data_cancelamento": _data(linha["DT_CANCEL"]),
                "setor": _ou_nulo(linha["SETOR_ATIV"]),
            }
        else:
            recente = mais_recente.loc[codigo]
            empresa = {
                "codigo_cvm": codigo,
                "cnpj": _digitos(recente["CNPJ_CIA"]),
                "nome": _aparar(recente["DENOM_CIA"]),
                "nome_comercial": None,
                "situacao": "DESCONHECIDA",
                "data_registro": None,
                "data_cancelamento": None,
                "setor": None,
            }
        termos = [empresa["nome"], empresa["nome_comercial"], *anteriores]
        empresa["busca"] = "|".join(dict.fromkeys(sem_acentos(t) for t in termos if t))
        empresas.append(empresa)
    nomes_anteriores = [
        {"codigo_cvm": c, "nome": n, "primeiro_ano": int(p), "ultimo_ano": int(u)}
        for c, n, p, u in nomes[nomes["CD_CVM"].isin(set(codigos))].itertuples(index=False, name=None)
    ]
    return empresas, nomes_anteriores


# --- escrita ---


def _gravar(conexao, tabela: str, linhas: list[dict], colunas: list[str], tipos: dict[str, str]) -> None:
    if not linhas:
        return
    quadro = pd.DataFrame(linhas, columns=colunas)
    for coluna, tipo in tipos.items():
        if tipo == "double":
            quadro[coluna] = quadro[coluna].astype("Float64")
        elif tipo == "texto":
            quadro[coluna] = quadro[coluna].map(lambda x: None if x is None else str(x)).astype(object)
    conexao.register("quadro", quadro)
    selecao = ", ".join(f'cast("{c}" as decimal(38,2))' if tipos.get(c) == "texto" else f'"{c}"' for c in colunas)
    conexao.execute(f"insert into {tabela} select {selecao} from quadro")
    conexao.unregister("quadro")


def transformar(brutos: dict[int, Path], cadastro: Path, destino: Path) -> list:
    """Escreve as tabelas finais em `destino`. As verificações nos dados chegam na US2; por ora, lista vazia."""
    todos_os_indices = com_ano(ler_indices(brutos))
    indices = escolher_documentos(todos_os_indices)
    demonstracoes, com_linhas = ler_demonstracoes(brutos)
    por_documento = _linhas_por_documento(demonstracoes)

    documentos, resultados, motivos, premissas = [], [], [], []
    for indice in indices.itertuples(index=False):
        chave = (indice.CD_CVM, indice.DT_REFER, indice.VERSAO)
        documento, calculo = processar_documento(indice, por_documento.get(chave), chave in com_linhas)
        documentos.append(documento)
        if calculo is None:
            continue
        identificacao = {"codigo_cvm": documento["codigo_cvm"], "ano": documento["ano"]}
        resultados.append({**identificacao, **calculo.valores, **calculo.indicadores})
        motivos += [{**identificacao, "campo": c, "motivo": m} for c, m in calculo.motivos.items()]
        premissas += [{**identificacao, "campo": c, "premissa": p} for c, ps in calculo.premissas.items() for p in ps]

    empresas, nomes_anteriores = montar_empresas(cadastro, todos_os_indices, {d["codigo_cvm"] for d in documentos})

    with duckdb.connect(str(destino)) as conexao:
        conexao.execute(DDL)
        _gravar(conexao, "empresas", empresas, list(empresas[0]) if empresas else [], {})
        _gravar(conexao, "nomes_anteriores", nomes_anteriores, ["codigo_cvm", "nome", "primeiro_ano", "ultimo_ano"], {})
        _gravar(conexao, "documentos", documentos, list(documentos[0]) if documentos else [], {})
        _gravar(
            conexao,
            "resultados",
            resultados,
            ["codigo_cvm", "ano", *VALORES, *INDICADORES],
            {**dict.fromkeys(VALORES, "texto"), **dict.fromkeys(INDICADORES, "double")},
        )
        _gravar(conexao, "motivos", motivos, ["codigo_cvm", "ano", "campo", "motivo"], {})
        _gravar(conexao, "premissas_aplicadas", premissas, ["codigo_cvm", "ano", "campo", "premissa"], {})
    return []
