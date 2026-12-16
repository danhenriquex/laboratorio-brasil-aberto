"""Catálogo: a fonte única dos valores-base, indicadores, premissas e motivos (research.md R7–R9; FR-008).

As duas transformações tiram daqui os nomes das colunas e as contas; as respostas e o `GET /v1/indicadores`, os
textos. Nenhum texto traz juízo de valor (FR-017).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import NamedTuple


class Termo(NamedTuple):
    """Uma conta de uma demonstração, somada (`sinal` 1) ou subtraída (`sinal` −1)."""

    demonstracao: str  # BPA, BPP ou DRE
    conta: str
    sinal: int = 1


@dataclass(frozen=True)
class DefinicaoValor:
    id: str
    nome: str
    contas: str
    consolidada: tuple[Termo, ...]
    individual: tuple[Termo, ...]
    observacao: str | None = None
    vale_em_todos_os_formatos: bool = False
    coluna_da_cvm: str = "ÚLTIMO"  # ORDEM_EXERC da linha usada
    origem: str | None = None  # para os valores do comparativo: o valor do ÚLTIMO de que são o PENÚLTIMO

    def termos(self, demonstracao: str) -> tuple[Termo, ...]:
        return self.consolidada if demonstracao == "consolidada" else self.individual

    def como_documento(self) -> dict:
        return {"id": self.id, "nome": self.nome, "contas": self.contas, "observacao": self.observacao}


@dataclass(frozen=True)
class DefinicaoIndicador:
    id: str
    nome: str
    formula: str
    unidade: str  # % ou razao
    vazio_quando: str

    def como_documento(self) -> dict:
        return {
            "id": self.id,
            "nome": self.nome,
            "formula": self.formula,
            "unidade": self.unidade,
            "vazio_quando": self.vazio_quando,
        }


@dataclass(frozen=True)
class Premissa:
    id: str
    texto: str

    def como_documento(self) -> dict:
        return {"id": self.id, "texto": self.texto}


def _mesmas(*termos: Termo) -> dict:
    return {"consolidada": termos, "individual": termos}


_RECEITA = _mesmas(Termo("DRE", "3.01"))
_LUCRO = _mesmas(Termo("DRE", "3.11"))
_PATRIMONIO_CONTROLADORES = {
    "consolidada": (Termo("BPP", "2.03"), Termo("BPP", "2.03.09", -1)),
    "individual": (Termo("BPP", "2.03"),),
}

VALORES: tuple[DefinicaoValor, ...] = (
    DefinicaoValor("receita_liquida", "Receita líquida", "DRE 3.01", **_RECEITA),
    DefinicaoValor(
        "resultado_bruto",
        "Resultado bruto",
        "DRE 3.03",
        **_mesmas(Termo("DRE", "3.03")),
        observacao="Receita líquida menos o custo dos bens e serviços (DRE 3.02).",
    ),
    DefinicaoValor("lucro_liquido", "Lucro líquido", "DRE 3.11", **_LUCRO, vale_em_todos_os_formatos=True),
    DefinicaoValor(
        "lucro_controladores",
        "Lucro atribuído aos controladores",
        "DRE 3.11.01 (consolidada); DRE 3.11 (individual)",
        consolidada=(Termo("DRE", "3.11.01"),),
        individual=(Termo("DRE", "3.11"),),
        observacao="Na demonstração individual, todo o lucro é dos controladores.",
        vale_em_todos_os_formatos=True,
    ),
    DefinicaoValor("patrimonio_liquido", "Patrimônio líquido", "BPP 2.03", **_mesmas(Termo("BPP", "2.03"))),
    DefinicaoValor(
        "patrimonio_controladores",
        "Patrimônio líquido dos controladores",
        "BPP 2.03 − 2.03.09 (consolidada); BPP 2.03 (individual)",
        **_PATRIMONIO_CONTROLADORES,
        observacao="2.03.09 é a participação dos acionistas não controladores.",
    ),
    DefinicaoValor("ativo_total", "Ativo total", "BPA 1", **_mesmas(Termo("BPA", "1")), vale_em_todos_os_formatos=True),
    DefinicaoValor("ativo_circulante", "Ativo circulante", "BPA 1.01", **_mesmas(Termo("BPA", "1.01"))),
    DefinicaoValor("passivo_circulante", "Passivo circulante", "BPP 2.01", **_mesmas(Termo("BPP", "2.01"))),
    DefinicaoValor(
        "divida_bruta",
        "Dívida bruta",
        "BPP 2.01.04 + 2.02.01",
        **_mesmas(Termo("BPP", "2.01.04"), Termo("BPP", "2.02.01")),
        observacao="Empréstimos e financiamentos, de curto e de longo prazo.",
    ),
    DefinicaoValor(
        "caixa",
        "Caixa e aplicações financeiras",
        "BPA 1.01.01 + 1.01.02",
        **_mesmas(Termo("BPA", "1.01.01"), Termo("BPA", "1.01.02")),
        observacao="Caixa e equivalentes de caixa mais aplicações financeiras de curto prazo.",
    ),
    DefinicaoValor(
        "receita_anterior",
        "Receita líquida do ano anterior",
        "DRE 3.01, comparativo do mesmo documento",
        **_RECEITA,
        coluna_da_cvm="PENÚLTIMO",
        origem="receita_liquida",
    ),
    DefinicaoValor(
        "lucro_anterior",
        "Lucro líquido do ano anterior",
        "DRE 3.11, comparativo do mesmo documento",
        **_LUCRO,
        coluna_da_cvm="PENÚLTIMO",
        origem="lucro_liquido",
    ),
    DefinicaoValor(
        "patrimonio_controladores_inicio",
        "Patrimônio líquido dos controladores no início do ano",
        "BPP 2.03 − 2.03.09 (consolidada); BPP 2.03 (individual), comparativo do mesmo documento",
        **_PATRIMONIO_CONTROLADORES,
        observacao="O saldo do fim do ano anterior, como publicado no documento deste ano.",
        coluna_da_cvm="PENÚLTIMO",
        origem="patrimonio_controladores",
    ),
)

INDICADORES: tuple[DefinicaoIndicador, ...] = (
    DefinicaoIndicador(
        "margem_liquida", "Margem líquida", "lucro_liquido / receita_liquida", "%", "receita ausente ou ≤ 0"
    ),
    DefinicaoIndicador(
        "margem_bruta",
        "Margem bruta",
        "resultado_bruto / receita_liquida",
        "%",
        "resultado bruto ausente, receita ausente ou ≤ 0",
    ),
    DefinicaoIndicador(
        "roe",
        "Retorno sobre o patrimônio dos controladores",
        "lucro_controladores / média(patrimonio_controladores_inicio, patrimonio_controladores)",
        "%",
        "patrimônio do início ou do fim ausente ou ≤ 0",
    ),
    DefinicaoIndicador(
        "divida_liquida_sobre_pl",
        "Dívida líquida sobre o patrimônio líquido",
        "(divida_bruta − caixa) / patrimonio_liquido",
        "razao",
        "dívida ausente, patrimônio ausente ou ≤ 0",
    ),
    DefinicaoIndicador(
        "liquidez_corrente",
        "Liquidez corrente",
        "ativo_circulante / passivo_circulante",
        "razao",
        "passivo circulante ausente ou ≤ 0",
    ),
    DefinicaoIndicador(
        "crescimento_receita",
        "Crescimento nominal da receita",
        "receita_liquida / receita_anterior − 1",
        "%",
        "base ausente ou ≤ 0",
    ),
    DefinicaoIndicador(
        "crescimento_lucro",
        "Crescimento nominal do lucro",
        "lucro_liquido / lucro_anterior − 1",
        "%",
        "base ausente ou ≤ 0",
    ),
    DefinicaoIndicador(
        "giro_do_ativo",
        "Giro do ativo",
        "receita_liquida / ativo_total",
        "razao",
        "receita ausente, ativo total ausente ou ≤ 0",
    ),
)

PREMISSAS_GERAIS: tuple[Premissa, ...] = (
    Premissa(
        "consolidada-quando-existe",
        "Usa a demonstração consolidada quando a empresa a publicou no ano; senão, a individual.",
    ),
    Premissa(
        "versao-mais-recente",
        "Usa a versão mais recente do documento entregue à CVM; as versões anteriores não são publicadas nos arquivos.",
    ),
    Premissa(
        "comparativo-do-mesmo-documento",
        "O patrimônio do início do ano e os números do ano anterior vêm do comparativo do mesmo documento, e não do "
        "documento do ano anterior, que a empresa pode ter reapresentado.",
    ),
    Premissa(
        "formato-financeiro",
        "Instituições financeiras e seguradoras usam outro plano de contas: só o ativo total e os lucros são "
        "devolvidos, e os indicadores vêm vazios.",
    ),
    Premissa(
        "arredondamento-na-resposta",
        "Valores em reais com 2 casas, convertidos da escala publicada sem ponto flutuante. Indicadores calculados "
        "sem arredondar e arredondados só na resposta, para 2 casas, com meio para cima.",
    ),
    Premissa(
        "ano-possivelmente-incompleto",
        "Um ano é marcado como possivelmente incompleto até 1º de junho do ano seguinte (horário de Brasília), "
        "enquanto as empresas ainda entregam e reapresentam o documento.",
    ),
    Premissa(
        "sem-juizo-de-valor",
        "O serviço apresenta números, fórmulas e premissas. Não classifica nem interpreta os resultados e não é "
        "aconselhamento financeiro.",
    ),
)

PREMISSAS_DE_VALOR: tuple[Premissa, ...] = (
    Premissa("soma-parcial", "Só uma das contas da soma foi publicada; o valor usa a que existe."),
)

MOTIVOS: tuple[Premissa, ...] = (
    Premissa("conta-ausente", "A empresa não publicou a conta usada no cálculo."),
    Premissa(
        "nao-se-aplica-ao-formato",
        "O valor ou indicador não se aplica ao plano de contas de instituições financeiras e seguradoras.",
    ),
    Premissa("denominador-zero-ou-negativo", "O denominador da fórmula é zero ou negativo."),
    Premissa(
        "sem-patrimonio-do-inicio",
        "O documento não traz o patrimônio do início do ano (por exemplo, o primeiro documento da empresa).",
    ),
    Premissa("base-negativa-ou-zero", "O valor do ano anterior é zero ou negativo, e a variação perde o sentido."),
)

_VALORES = {v.id: v for v in VALORES}
_INDICADORES = {i.id: i for i in INDICADORES}


def valor(id_valor: str) -> DefinicaoValor:
    return _VALORES[id_valor]


def indicador(id_indicador: str) -> DefinicaoIndicador:
    return _INDICADORES[id_indicador]


def como_documento() -> dict:
    """O corpo de `dados` do `GET /v1/indicadores`."""
    return {
        "valores": [v.como_documento() for v in VALORES],
        "indicadores": [i.como_documento() for i in INDICADORES],
        "premissas": [p.como_documento() for p in PREMISSAS_GERAIS + PREMISSAS_DE_VALOR],
        "motivos": [m.como_documento() for m in MOTIVOS],
    }
