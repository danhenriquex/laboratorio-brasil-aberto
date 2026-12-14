"""Entradas, dinheiro, procedência e a composição das respostas (data-model.md). Não importa FastAPI nem httpx."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from portal_transparencia.erros import EntradaInvalida, RespostaInesperada
from portal_transparencia.programas import CATALOGO, Programa

FONTE = "Portal da Transparência do Governo Federal (CGU)"
URL_DOCUMENTACAO = "https://api.portaldatransparencia.gov.br/swagger-ui/index.html"
LICENCA = "Decreto nº 8.777/2016 (Política de Dados Abertos do Poder Executivo federal)"

MES_INICIAL = "2004-01"
DADOS = ("transferencias", "beneficios")
CAMPOS_DA_TAREFA = ("dados", "codigo_ibge", "inicio", "fim")

# re.ASCII: \d não aceita dígitos de outros alfabetos.
_IBGE = re.compile(r"\d{7}", re.ASCII)
_MES = re.compile(r"(\d{4})-(\d{2})", re.ASCII)
_VALOR_BR = re.compile(r"(- ?)?\d{1,3}(\.\d{3})*,\d{2}", re.ASCII)  # "- 3.110,00": sinal com espaço, visto na fonte
# Códigos de UF do IBGE (data-model.md).
_UFS = {*range(11, 18), *range(21, 30), 31, 32, 33, 35, 41, 42, 43, 50, 51, 52, 53}
_CENTAVO = Decimal("0.01")


# --- procedência ---


@dataclass(frozen=True)
class Consulta:
    """Uma consulta à fonte usada numa resposta: uma página, um programa ou o catálogo de tipos (R12)."""

    url_fonte: str
    coletado_em: datetime
    desatualizado: bool = False


@dataclass(frozen=True)
class Procedencia:
    url_fonte: str
    coletado_em: datetime
    desatualizado: bool
    consultas: tuple[Consulta, ...]

    @classmethod
    def de(cls, consultas: Sequence[Consulta], url_base: str) -> Procedencia:
        """Uma consulta: a URL dela. Várias: a base da API, a coleta mais antiga e o OU de `desatualizado` (R12)."""
        if not consultas:
            raise ValueError("a procedência precisa de pelo menos uma consulta")
        consultas = tuple(consultas)
        return cls(
            url_fonte=consultas[0].url_fonte if len(consultas) == 1 else url_base,
            coletado_em=min(c.coletado_em for c in consultas),
            desatualizado=any(c.desatualizado for c in consultas),
            consultas=consultas,
        )


def formatar_momento(momento: datetime) -> str:
    momento = momento.astimezone(UTC)
    return momento.strftime("%Y-%m-%dT%H:%M:%S.") + f"{momento.microsecond // 1000:03d}Z"


def meta(procedencia: Procedencia) -> dict[str, Any]:
    p = procedencia
    return {
        "fonte": FONTE,
        "url_fonte": p.url_fonte,
        "url_documentacao": URL_DOCUMENTACAO,
        "licenca": LICENCA,
        "coletado_em": formatar_momento(p.coletado_em),
        "desatualizado": p.desatualizado,
        "consultas": [
            {"url_fonte": c.url_fonte, "coletado_em": formatar_momento(c.coletado_em), "desatualizado": c.desatualizado}
            for c in p.consultas
        ],
    }


# --- entradas ---


def _erro(campo: str, mensagem: str) -> EntradaInvalida:
    return EntradaInvalida(mensagem, erros=[{"campo": campo, "mensagem": mensagem}])


def validar_codigo_ibge(texto: Any) -> str:
    if not isinstance(texto, str) or not _IBGE.fullmatch(texto):
        if isinstance(texto, str) and re.fullmatch(r"\d{1,2}", texto, re.ASCII):
            raise _erro("codigo_ibge", f"o serviço trata municípios: use o código IBGE de 7 dígitos, recebi {texto!r}")
        raise _erro("codigo_ibge", f"código IBGE de município inválido: use 7 dígitos, recebi {texto!r}")
    if int(texto[:2]) not in _UFS:
        raise _erro("codigo_ibge", f"código IBGE de município inválido: {texto[:2]} não é um código de UF, recebi {texto!r}")
    return texto


def validar_mes(texto: Any, hoje: date) -> str:
    corrente = f"{hoje.year:04d}-{hoje.month:02d}"
    m = _MES.fullmatch(texto) if isinstance(texto, str) else None
    if m is None or not 1 <= int(m.group(2)) <= 12:
        raise _erro("mes", f"mês inválido: use AAAA-MM, recebi {texto!r}")
    if not MES_INICIAL <= texto <= corrente:
        raise _erro("mes", f"mês fora do intervalo: use de {MES_INICIAL} até {corrente}, recebi {texto!r}")
    return texto


def mes_fonte(mes: str) -> str:
    return mes.replace("-", "")


def validar_municipio_e_mes(codigo_ibge: Any, mes: Any, hoje: date) -> tuple[str, str]:
    """Valida os dois campos do caminho e junta os erros (FR-030)."""
    erros: list[dict[str, str]] = []
    resultado = []
    for funcao, valor in ((validar_codigo_ibge, (codigo_ibge,)), (validar_mes, (mes, hoje))):
        try:
            resultado.append(funcao(*valor))
        except EntradaInvalida as erro:
            erros += erro.erros or []
    if erros:
        raise EntradaInvalida("; ".join(e["mensagem"] for e in erros), erros=erros)
    return resultado[0], resultado[1]


def meses_do_periodo(inicio: str, fim: str) -> list[str]:
    ano, mes = int(inicio[:4]), int(inicio[5:])
    meses = []
    while f"{ano:04d}-{mes:02d}" <= fim:
        meses.append(f"{ano:04d}-{mes:02d}")
        ano, mes = (ano + 1, 1) if mes == 12 else (ano, mes + 1)
    return meses


@dataclass(frozen=True)
class PedidoTarefa:
    dados: str
    codigo_ibge: str
    inicio: str
    fim: str
    meses: tuple[str, ...]

    @property
    def chave(self) -> tuple[str, str, str, str]:
        return (self.dados, self.codigo_ibge, self.inicio, self.fim)


def validar_pedido_tarefa(corpo: Any, hoje: date, periodo_max: int) -> PedidoTarefa:
    """O corpo de `POST /v1/tarefas`: `{dados, codigo_ibge, inicio, fim}`, sem outros campos (data-model.md)."""
    if not isinstance(corpo, Mapping):
        raise _erro("corpo", "o corpo precisa ser um objeto JSON com dados, codigo_ibge, inicio e fim")
    erros: list[dict[str, str]] = []

    def anotar(campo: str, mensagem: str) -> None:
        erros.append({"campo": campo, "mensagem": mensagem})

    for campo in corpo:
        if campo not in CAMPOS_DA_TAREFA:
            anotar(str(campo), f"campo desconhecido: {campo!r}")
    for campo in CAMPOS_DA_TAREFA:
        if campo not in corpo:
            anotar(campo, f"campo obrigatório ausente: {campo}")

    dados = corpo.get("dados")
    if "dados" in corpo and dados not in DADOS:
        anotar("dados", f"dados precisa ser transferencias ou beneficios, recebi {dados!r}")

    validos: dict[str, str] = {}
    for campo, funcao, argumentos in (
        ("codigo_ibge", validar_codigo_ibge, ()),
        ("inicio", validar_mes, (hoje,)),
        ("fim", validar_mes, (hoje,)),
    ):
        if campo in corpo:
            try:
                validos[campo] = funcao(corpo[campo], *argumentos)
            except EntradaInvalida as erro:
                anotar(campo, erro.detalhe)

    meses: list[str] = []
    if "inicio" in validos and "fim" in validos:
        if validos["inicio"] > validos["fim"]:
            anotar("fim", f"o fim ({validos['fim']}) vem antes do início ({validos['inicio']})")
        else:
            meses = meses_do_periodo(validos["inicio"], validos["fim"])
            if len(meses) > periodo_max:
                anotar("fim", f"o período tem {len(meses)} meses; o máximo é {periodo_max} meses, contando o início e o fim")

    if erros:
        raise EntradaInvalida("; ".join(e["mensagem"] for e in erros), erros=erros)
    return PedidoTarefa(dados, validos["codigo_ibge"], validos["inicio"], validos["fim"], tuple(meses))


# --- dinheiro ---


def ler_valor_br(texto: Any) -> Decimal:
    """Valor das transferências: texto no formato brasileiro, `"1.547.928,64"` (research.md, R5).

    O negativo vem como `"-1.234,56"` ou, às vezes, com um espaço depois do sinal: `"- 3.110,00"`.
    """
    if not isinstance(texto, str) or not _VALOR_BR.fullmatch(texto):
        raise RespostaInesperada(f"valor fora do formato esperado: {str(texto)[:20]!r}")
    return Decimal(texto.replace(" ", "").replace(".", "").replace(",", "."))


def ler_valor_json(valor: Any) -> Decimal:
    """Valor dos benefícios: número JSON lido como `Decimal` (`parse_float=Decimal`), nunca `float`."""
    if isinstance(valor, bool) or not isinstance(valor, (Decimal, int)):
        raise RespostaInesperada(f"valor fora do formato esperado: {str(valor)[:20]!r}")
    numero = Decimal(valor)
    if not numero.is_finite():
        raise RespostaInesperada("valor não finito")
    return numero


def formatar_dinheiro(valor: Decimal) -> str:
    try:
        texto = str(valor.quantize(_CENTAVO, rounding=ROUND_HALF_UP))
    except InvalidOperation as erro:  # pragma: no cover - valores absurdos
        raise RespostaInesperada("valor fora da faixa") from erro
    return "0.00" if texto == "-0.00" else texto


# --- mês de transferências (US1) ---

PREMISSAS_TRANSFERENCIAS = (
    {
        "id": "cobertura",
        "texto": (
            "O total soma todos os itens que o Portal da Transparência atribui ao município no mês: as transferências "
            "constitucionais e royalties (FPM, FUNDEB e complementação da União, royalties, ITR, CIDE) e as legais, "
            "voluntárias e específicas, a qualquer favorecido sediado no município (prefeitura, fundos municipais, "
            "entidades e empresas). Não entram tributos próprios, transferências estaduais nem benefícios pagos a "
            "pessoas, que estão em /beneficios."
        ),
    },
    {
        "id": "lista-vazia",
        "texto": (
            "Quando a fonte não devolve nenhum item, publicado é false e o total é zero. A fonte responde igual a um "
            "mês sem transferência, a um mês ainda não publicado e a um código IBGE que ela não conhece."
        ),
    },
    {
        "id": "defasagem",
        "texto": (
            "A fonte publica com defasagem (cerca de 1 mês nas transferências, observado em 2026-12-13) e pode revisar "
            "dados já publicados. O dado reflete a fonte na data de coleta."
        ),
    },
    {
        "id": "mes-parcial",
        "texto": (
            "O mês corrente e o anterior podem estar publicados só em parte: a fonte publica as transferências ao longo "
            "do mês (em 2026-12-14, o mês corrente já tinha os itens do primeiro decêndio). Nesses meses, publicado é "
            "true e o total ainda pode crescer."
        ),
    },
)

_SEM_ACENTO = str.maketrans("áàâãéêíóôõúüçÁÀÂÃÉÊÍÓÔÕÚÜÇ", "aaaaeeiooouucAAAAEEIOOOUUC")
_CPF = re.compile(r"[\d*]{3}\.[\d*]{3}\.[\d*]{3}-[\d*]{2}|\d{11}", re.ASCII)


def _texto(item: Mapping, campo: str) -> str:
    valor = item.get(campo)
    if not isinstance(valor, str):
        raise RespostaInesperada(f"campo {campo} ausente ou fora do formato no item {item.get('id')!r}")
    return valor


def _codigo_nome(item: Mapping, campo: str, *, obrigatorio: bool = True) -> dict[str, Any]:
    valor = item.get(campo)
    if not isinstance(valor, Mapping):
        if obrigatorio:
            raise RespostaInesperada(f"campo {campo} ausente ou fora do formato no item {item.get('id')!r}")
        return {"codigo": None, "nome": None}
    codigo, nome = valor.get("codigo"), valor.get("descricao")
    return {"codigo": None if codigo is None else str(codigo), "nome": None if nome is None else str(nome)}


def e_pessoa_fisica(tipo_favorecido: str, favorecido: Mapping | None) -> bool:
    """Pessoa física pelo tipo ("pessoa fisica") ou por um código com formato de CPF (FR-028)."""
    if "pessoa fisica" in tipo_favorecido.translate(_SEM_ACENTO).lower():
        return True
    codigo = favorecido.get("codigo") if isinstance(favorecido, Mapping) else None
    return isinstance(codigo, str) and _CPF.fullmatch(codigo.strip()) is not None


def _item_transferencia(item: Mapping) -> tuple[dict[str, Any], Decimal]:
    if not isinstance(item.get("id"), int) or isinstance(item.get("id"), bool):
        raise RespostaInesperada("item de transferência sem id")
    valor = ler_valor_br(item.get("valor"))
    tipo_favorecido = _texto(item, "tipoFavorecido")
    favorecido = None if e_pessoa_fisica(tipo_favorecido, item.get("favorecido")) else _codigo_nome(item, "favorecido")
    return (
        {
            "id": item["id"],
            "tipo": _texto(item, "tipoTransferencia"),
            "valor": formatar_dinheiro(valor),
            "orgao": _codigo_nome(item, "orgao"),
            "tipo_favorecido": tipo_favorecido,
            "favorecido": favorecido,
            "funcao": _codigo_nome(item, "funcao", obrigatorio=False),
            "programa": _codigo_nome(item, "programa", obrigatorio=False),
            "acao": _codigo_nome(item, "acao", obrigatorio=False),
            "modalidade": _codigo_nome(item, "modalidadeAplicacaoDespesa", obrigatorio=False),
        },
        valor,
    )


def montar_mes_transferencias(ibge: str, mes: str, itens: Sequence[Mapping], tipos: Sequence[Mapping]) -> dict[str, Any]:
    """O mês como o contrato o define (MesTransferencias, sem `meta`). Valores somados em `Decimal`, exatos (FR-002)."""
    catalogo: dict[str, int] = {}
    for tipo in tipos:
        if isinstance(tipo, Mapping) and isinstance(tipo.get("descricao"), str) and isinstance(tipo.get("id"), int):
            catalogo[tipo["descricao"]] = tipo["id"]
    if not catalogo:
        raise RespostaInesperada("catálogo de tipos de transferência vazio ou fora do formato")

    lidos = [_item_transferencia(item) for item in itens]
    por_tipo: dict[str, list] = {nome: [Decimal(0), 0] for nome in catalogo}
    por_favorecido: dict[str, Decimal] = {}
    total = Decimal(0)
    for item, valor in lidos:
        soma = por_tipo.setdefault(item["tipo"], [Decimal(0), 0])
        soma[0] += valor
        soma[1] += 1
        por_favorecido[item["tipo_favorecido"]] = por_favorecido.get(item["tipo_favorecido"], Decimal(0)) + valor
        total += valor

    lidos.sort(key=lambda par: (par[0]["tipo"], -par[1], par[0]["id"]))
    return {
        "municipio": {"codigo_ibge": ibge},
        "mes": mes,
        "publicado": bool(lidos),
        "total": formatar_dinheiro(total),
        "por_tipo": [
            {
                "id": catalogo.get(nome),
                "nome": nome,
                "reconhecido": nome in catalogo,
                "total": formatar_dinheiro(soma),
                "itens": quantidade,
            }
            for nome, (soma, quantidade) in por_tipo.items()
        ],
        "por_tipo_favorecido": [
            {"tipo_favorecido": nome, "total": formatar_dinheiro(por_favorecido[nome])} for nome in sorted(por_favorecido)
        ],
        "itens": [item for item, _ in lidos],
        "premissas": [dict(p) for p in PREMISSAS_TRANSFERENCIAS],
    }


# --- mês de benefícios (US5) ---

PREMISSAS_BENEFICIOS = (
    {
        "id": "so-agregados",
        "texto": (
            "Só números agregados por município: valor pago e quantidade de beneficiários de cada programa. Nenhum dado "
            "de pessoa (nome, CPF, NIS) é consultado ou devolvido."
        ),
    },
    {
        "id": "lista-vazia",
        "texto": (
            "Programa sem dado no mês vem com publicado false e sem valor: a fonte responde igual a um programa fora de "
            "vigência, a um mês ainda não publicado e a um município sem pagamento. O total soma só os publicados."
        ),
    },
    {
        "id": "linhas-somadas",
        "texto": (
            "A fonte devolve uma linha por município e programa. Se vier mais de uma, os valores e os beneficiários são "
            "somados (inferido)."
        ),
    },
    {
        "id": "defasagem",
        "texto": (
            "A fonte publica com defasagem (cerca de 2 meses nos benefícios, observado em 2026-12-13) e pode revisar "
            "dados já publicados. O dado reflete a fonte na data de coleta."
        ),
    },
    {
        "id": "mes-parcial",
        "texto": (
            "Os meses mais recentes podem estar publicados só em parte, programa a programa: um programa com "
            "publicado true ainda pode ter o valor revisto, e um com publicado false pode ainda não ter saído."
        ),
    },
)
_UF = re.compile(r"^[A-Z]{2}$")


def _beneficiarios(valor: Any) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < 0:
        raise RespostaInesperada(f"quantidade de beneficiários fora do formato esperado: {str(valor)[:20]!r}")
    return valor


def _municipio_da_linha(linha: Mapping) -> dict[str, str]:
    municipio = linha.get("municipio")
    if not isinstance(municipio, Mapping):
        return {}
    achado: dict[str, str] = {}
    if isinstance(nome := municipio.get("nomeIBGE"), str) and nome.strip():
        achado["nome"] = nome.strip()
    uf = municipio.get("uf")
    if isinstance(uf, Mapping) and isinstance(sigla := uf.get("sigla"), str) and _UF.match(sigla):
        achado["uf"] = sigla
    return achado


CAMPOS_AGREGADOS = ("valor", "quantidadeBeneficiados", "tipo", "municipio")


def so_agregados(linhas: Sequence[Any]) -> list[Any]:
    """As linhas só com os campos agregados, antes de guardar: nenhum dado de pessoa fica nem na memória (FR-027)."""
    return [{k: linha[k] for k in CAMPOS_AGREGADOS if k in linha} if isinstance(linha, Mapping) else linha for linha in linhas]


def montar_programa(programa: Programa, linhas: Sequence[Mapping]) -> tuple[dict[str, Any], Decimal | None, dict[str, str]]:
    """Um programa no mês: (BeneficioPrograma sem `meta`, valor somado ou None, município da primeira linha).

    Só `valor`, `quantidadeBeneficiados`, o nome do programa e o município saem das linhas: nenhum outro campo,
    para que nenhum dado de pessoa passe adiante (FR-027).
    """
    nome = programa.nome
    if not linhas:
        return (
            {"programa": {"id": programa.id, "nome": nome}, "publicado": False, "valor": None, "beneficiarios": None},
            None,
            {},
        )
    valor, beneficiarios = Decimal(0), 0
    for linha in linhas:
        if not isinstance(linha, Mapping):
            raise RespostaInesperada("linha de benefício fora do formato esperado")
        valor += ler_valor_json(linha.get("valor"))
        beneficiarios += _beneficiarios(linha.get("quantidadeBeneficiados"))
    tipo = linhas[0].get("tipo")
    if isinstance(tipo, Mapping) and isinstance(detalhe := tipo.get("descricaoDetalhada"), str) and detalhe.strip():
        nome = detalhe.strip()
    dados = {
        "programa": {"id": programa.id, "nome": nome},
        "publicado": True,
        "valor": formatar_dinheiro(valor),
        "beneficiarios": beneficiarios,
    }
    return dados, valor, _municipio_da_linha(linhas[0])


def montar_mes_beneficios(ibge: str, mes: str, respostas: Mapping[str, Sequence[Mapping]]) -> dict[str, Any]:
    """O mês como o contrato o define (MesBeneficios), com os programas sem `meta`. `respostas`: id → linhas."""
    programas, total, municipio = [], Decimal(0), {"codigo_ibge": ibge}
    for programa in CATALOGO:
        try:
            dados, valor, do_municipio = montar_programa(programa, respostas.get(programa.id, []))
        except RespostaInesperada as erro:
            raise erro.da_parte(f"programa {programa.id} de {ibge} em {mes}") from None
        programas.append(dados)
        if valor is not None:
            total += valor
            if len(municipio) == 1 and do_municipio:
                municipio.update(do_municipio)
    return {
        "municipio": municipio,
        "mes": mes,
        "total": formatar_dinheiro(total),
        "programas": programas,
        "premissas": [dict(p) for p in PREMISSAS_BENEFICIOS],
    }


# --- série de um período (US2) ---


def montar_serie(pedido: PedidoTarefa, meses: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """A série de uma tarefa: os meses em ordem, cada um com o seu `meta`, e o total exato (data-model.md, Serie)."""
    return {
        "dados": pedido.dados,
        "codigo_ibge": pedido.codigo_ibge,
        "inicio": pedido.inicio,
        "fim": pedido.fim,
        "meses": list(meses),
        "total": formatar_dinheiro(sum((Decimal(m["total"]) for m in meses), Decimal(0))),
        "meses_desatualizados": sum(1 for m in meses if m["meta"]["desatualizado"]),
    }
