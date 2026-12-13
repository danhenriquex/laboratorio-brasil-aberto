"""Entidades, validação de entradas e normalização (data-model.md). Não importa FastAPI nem httpx."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from proposicoes_camara.erros import EntradaInvalida, RespostaInesperada
from proposicoes_camara.tipos import validar_tipo

FONTE = "Câmara dos Deputados — Dados Abertos"
URL_DOCUMENTACAO = "https://dadosabertos.camara.leg.br/swagger/api.html"
LICENCA = "sem licença formal; dados públicos e gratuitos (FAQ da Câmara)"

ITENS_MAXIMO = 100
TEXTO_MAXIMO = 100

# re.ASCII: \d não aceita dígitos de outros alfabetos.
_ID_PROPOSICAO = re.compile(r"[1-9]\d{0,9}", re.ASCII)
_ID_VOTACAO = re.compile(r"\d{1,10}-\d{1,6}", re.ASCII)
_INTEIRO = re.compile(r"\d{1,9}", re.ASCII)
_DATA_HORA = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?", re.ASCII)
_DATA = re.compile(r"\d{4}-\d{2}-\d{2}", re.ASCII)


@dataclass(frozen=True)
class Consulta:
    """Uma consulta à fonte usada numa resposta (research.md, R11)."""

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
        """Uma consulta: a URL dela. Várias: a base da API, a coleta mais antiga e o OU de `desatualizado` (R11)."""
        if not consultas:
            raise ValueError("a procedência precisa de pelo menos uma consulta")
        consultas = tuple(consultas)
        return cls(
            url_fonte=consultas[0].url_fonte if len(consultas) == 1 else url_base,
            coletado_em=min(c.coletado_em for c in consultas),
            desatualizado=any(c.desatualizado for c in consultas),
            consultas=consultas,
        )


# --- identificadores ---


def validar_id_proposicao(texto: str) -> int:
    if not _ID_PROPOSICAO.fullmatch(texto):
        raise EntradaInvalida(f"identificador de proposição inválido: use um inteiro positivo de até 10 dígitos, recebi {texto!r}")
    return int(texto)


def validar_id_votacao(texto: str) -> str:
    if not _ID_VOTACAO.fullmatch(texto):
        raise EntradaInvalida(f"identificador de votação inválido: use o formato número-número (ex.: 2196833-373), recebi {texto!r}")
    return texto


# --- filtros da busca ---


@dataclass(frozen=True)
class Filtros:
    tipo: str | None = None
    numero: int | None = None
    ano: int | None = None
    palavra_chave: str | None = None
    autor: str | None = None
    pagina: int = 1
    itens: int = ITENS_MAXIMO


def _inteiro(nome: str, texto: str, minimo: int, maximo: int) -> int:
    if not _INTEIRO.fullmatch(texto) or not minimo <= int(texto) <= maximo:
        raise EntradaInvalida(f"{nome} precisa ser um inteiro de {minimo} a {maximo}, recebi {texto!r}")
    return int(texto)


def _texto(nome: str, texto: str) -> str:
    aparado = texto.strip()
    if not 1 <= len(aparado) <= TEXTO_MAXIMO:
        raise EntradaInvalida(f"{nome} precisa ter de 1 a {TEXTO_MAXIMO} caracteres")
    return aparado


def validar_filtros(params: Mapping[str, str], hoje: date) -> Filtros:
    """Filtros da busca (data-model.md, "Filtros da busca"). Valida tudo antes de qualquer consulta (FR-024)."""

    def valor(nome: str) -> str | None:
        return params.get(nome)

    tipo = validar_tipo(valor("tipo")) if valor("tipo") is not None else None
    numero = _inteiro("numero", valor("numero"), 1, 99999) if valor("numero") is not None else None
    ano = _inteiro("ano", valor("ano"), 1800, hoje.year) if valor("ano") is not None else None
    palavra_chave = _texto("palavra_chave", valor("palavra_chave")) if valor("palavra_chave") is not None else None
    autor = _texto("autor", valor("autor")) if valor("autor") is not None else None
    pagina = _inteiro("pagina", valor("pagina"), 1, 10**9) if valor("pagina") is not None else 1
    itens = _inteiro("itens", valor("itens"), 1, ITENS_MAXIMO) if valor("itens") is not None else ITENS_MAXIMO
    if tipo is None and ano is None and palavra_chave is None and autor is None:
        raise EntradaInvalida(
            "informe pelo menos um destes filtros: tipo, ano, palavra_chave ou autor (numero só vale junto com outro)"
        )
    return Filtros(tipo, numero, ano, palavra_chave, autor, pagina, itens)


def chave_filtros(filtros: Filtros) -> str:
    """Chave estável dos filtros, sem a página do consumidor (data-model.md, cópia guardada)."""
    partes = (filtros.tipo, filtros.numero, filtros.ano, filtros.palavra_chave, filtros.autor)
    return "|".join("" if p is None else str(p) for p in partes)


# --- datas ---


def ler_data_hora(valor: Any) -> str:
    """`AAAA-MM-DDTHH:MM[:SS]` da Câmara → `AAAA-MM-DDTHH:MM:SS`, sem fuso (research.md, R8)."""
    if not isinstance(valor, str) or not _DATA_HORA.fullmatch(valor):
        raise RespostaInesperada("uma data e hora veio fora do formato AAAA-MM-DDTHH:MM")
    try:
        return datetime.fromisoformat(valor).strftime("%Y-%m-%dT%H:%M:%S")
    except ValueError:
        raise RespostaInesperada("uma data e hora veio com valor inexistente") from None


def ler_data(valor: Any) -> str:
    if not isinstance(valor, str) or not _DATA.fullmatch(valor):
        raise RespostaInesperada("uma data veio fora do formato AAAA-MM-DD")
    try:
        return date.fromisoformat(valor).isoformat()
    except ValueError:
        raise RespostaInesperada("uma data veio com valor inexistente") from None


# --- vocabulários (data-model.md) ---


def _chave_vocabulario(valor: Any) -> str:
    if not isinstance(valor, str):
        raise RespostaInesperada("um voto ou orientação veio sem texto")
    sem_acento = unicodedata.normalize("NFKD", valor.strip().casefold())
    return "".join(c for c in sem_acento if not unicodedata.combining(c))


_VOTOS = {"sim": "sim", "nao": "nao", "abstencao": "abstencao", "obstrucao": "obstrucao", "artigo 17": "artigo_17"}
_ORIENTACOES = {"sim": "sim", "nao": "nao", "abstencao": "abstencao", "obstrucao": "obstrucao", "liberado": "liberado"}


def normalizar_voto(valor: Any) -> str:
    return _VOTOS.get(_chave_vocabulario(valor), "outro")


def normalizar_orientacao(valor: Any) -> str:
    return _ORIENTACOES.get(_chave_vocabulario(valor), "outro")


def ler_resultado(aprovacao: Any) -> str:
    if aprovacao is None:
        return "nao_informado"
    if aprovacao == 1 and not isinstance(aprovacao, bool):
        return "aprovada"
    if aprovacao == 0 and not isinstance(aprovacao, bool):
        return "rejeitada"
    raise RespostaInesperada("o resultado de uma votação veio com um valor desconhecido")


# --- URIs ---


def id_da_uri(uri: Any) -> int:
    """O identificador no fim de uma URI da API (`.../orgaos/180` → 180)."""
    final = uri.rstrip("/").rsplit("/", 1)[-1] if isinstance(uri, str) and not uri.endswith("/") else ""
    if not _INTEIRO.fullmatch(final):
        raise RespostaInesperada("uma referência da fonte veio sem identificador")
    return int(final)


def deputado_id_da_uri(uri: Any) -> int | None:
    if not isinstance(uri, str) or "/deputados/" not in uri:
        return None
    return id_da_uri(uri)


# --- leitura de campos ---


def texto_ou_nulo(valor: Any) -> str | None:
    """Texto aparado; vazio vira nulo."""
    if valor is None:
        return None
    if not isinstance(valor, str):
        raise RespostaInesperada("um campo de texto veio com outro tipo")
    return valor.strip() or None


def texto_obrigatorio(dados: Mapping[str, Any], campo: str) -> str:
    valor = dados.get(campo)
    if not isinstance(valor, str):
        raise RespostaInesperada(f"o campo {campo} veio ausente ou fora do formato")
    return valor.strip()


def inteiro_obrigatorio(dados: Mapping[str, Any], campo: str) -> int:
    valor = dados.get(campo)
    if not isinstance(valor, int) or isinstance(valor, bool):
        raise RespostaInesperada(f"o campo {campo} veio ausente ou fora do formato")
    return valor
