"""Endereçamento de um dispositivo, busca na árvore, vigência, serialização e citação (research R5, R7; contrato)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from normas_transito import textos
from normas_transito.anotacoes import Alteracao
from normas_transito.erros import EntradaInvalida, NaoEncontrado
from normas_transito.leitura import (
    Compilacao,
    No,
    parte_alinea,
    parte_artigo,
    parte_inciso,
    parte_item,
    parte_paragrafo,
)

NORMAS_ACEITAS = {"ctb", "lei-9503-1997"}

_ARTIGO = re.compile(r"^([1-9]\d{0,3})(?:-([A-Z]))?$")
_PARAGRAFO = re.compile(r"^(?:([1-9]\d{0,2})(?:-([A-Z]))?|unico)$")
_INCISO = re.compile(r"^([IVXLC]{1,8})(?:-([A-Z]))?$")
_ALINEA = re.compile(r"^([a-z])(?:-([A-Z]))?$")
_ITEM = re.compile(r"^([1-9]\d{0,2})$")

_DAO_TEXTO = {"redacao_dada", "incluido", "renumerado"}


@dataclass(frozen=True)
class Pedido:
    id: str
    rotulo: str


def _validar(params: dict, nome: str, padrao: re.Pattern) -> re.Match | None:
    valor = params.get(nome)
    if valor is None:
        return None
    achado = padrao.match(valor)
    if not achado:
        raise EntradaInvalida(f"o parâmetro {nome} está mal formado")
    return achado


def pedido(norma: str, params: dict) -> Pedido:
    """Valida a norma e os parâmetros e monta o id LexML e o rótulo por extenso do dispositivo pedido."""
    if norma not in NORMAS_ACEITAS:
        raise NaoEncontrado(textos.NAO_ENCONTREI_NORMA.format(norma=norma), cobertura=textos.COBERTURA)
    artigo = _validar(params, "artigo", _ARTIGO)
    if artigo is None:
        raise EntradaInvalida("o parâmetro artigo é obrigatório")
    paragrafo = _validar(params, "paragrafo", _PARAGRAFO)
    inciso = _validar(params, "inciso", _INCISO)
    alinea = _validar(params, "alinea", _ALINEA)
    item = _validar(params, "item", _ITEM)
    if alinea and not (inciso or paragrafo):
        raise EntradaInvalida("o parâmetro alinea exige inciso ou paragrafo")
    if item and not alinea:
        raise EntradaInvalida("o parâmetro item exige alinea")

    partes = [parte_artigo(int(artigo.group(1)), artigo.group(2))]
    if paragrafo:
        numero = paragrafo.group(1)
        partes.append(parte_paragrafo(int(numero) if numero else None, paragrafo.group(2)))
    elif inciso:
        partes.append(("cpt", None))
    if inciso:
        partes.append(parte_inciso(inciso.group(1), inciso.group(2)))
    if alinea:
        partes.append(parte_alinea(alinea.group(1), alinea.group(2)))
    if item:
        partes.append(parte_item(int(item.group(1))))
    return Pedido(
        id="_".join(p[0] for p in partes),
        rotulo=", ".join(p[1] for p in partes if p[1] is not None),
    )


def buscar(compilacao: Compilacao, alvo: Pedido) -> No:
    no = compilacao.indice.get(alvo.id)
    if no is None:
        raise NaoEncontrado(textos.NAO_ENCONTREI_DISPOSITIVO.format(rotulo=alvo.rotulo), cobertura=textos.COBERTURA)
    return no


def _iso(valor: date | None) -> str | None:
    return valor.isoformat() if valor else None


def vigencia(no: No, coleta: date) -> dict:
    """A vigência da última alteração que deu o texto, subindo aos ancestrais; sem cálculo de prazos (R5)."""
    atual: No | None = no
    alteracao: Alteracao | None = None
    while atual is not None and alteracao is None:
        relevantes = [
            a for a in atual.alteracoes if atual.estado != "em_vigor" or a.tipo in _DAO_TEXTO
        ]
        alteracao = relevantes[-1] if relevantes else None
        atual = atual.pai
    if alteracao is None:
        return {"desde": None, "descricao": textos.VIGENCIA_ORIGINAL, "aviso": None}

    aviso = None
    if alteracao.futura(coleta):
        aviso = textos.AVISO_VIGENCIA_FUTURA.format(texto=alteracao.vigencia_texto)
    elif alteracao.vigencia_texto and "após" in alteracao.vigencia_texto:
        aviso = textos.AVISO_PRAZO_RELATIVO
    return {
        "desde": _iso(alteracao.publicada_em),
        "descricao": alteracao.vigencia_texto or textos.VIGENCIA_NAO_INFORMADA,
        "aviso": aviso,
    }


def _alteracao(a: Alteracao, coleta: date) -> dict:
    norma = None
    if a.norma is not None:
        norma = {
            "tipo": a.norma.tipo,
            "numero": a.norma.numero,
            "data": a.norma.data.isoformat(),
            "publicada_em": _iso(a.norma.publicada_em),
            "urn": a.norma.urn,
            "url": a.norma.url,
        }
    return {
        "tipo": a.tipo,
        "norma": norma,
        "publicada_em": _iso(a.publicada_em),
        "vigencia_texto": a.vigencia_texto,
        "vigencia_futura": a.futura(coleta),
        "anotacao_original": a.anotacao_original,
    }


def serializar(no: No, coleta: date) -> dict:
    return {
        "id": no.id,
        "rotulo": no.rotulo,
        "nivel": no.nivel,
        "rotulo_fonte": no.rotulo_fonte,
        "texto": no.texto if no.estado == "em_vigor" and no.nivel != "artigo" else None,
        "estado": no.estado,
        "vigencia": vigencia(no, coleta),
        "alteracoes": [_alteracao(a, coleta) for a in no.alteracoes],
        "subdispositivos": [serializar(f, coleta) for f in no.filhos],
        "tipo": "texto_legal",
    }


def citacao(no: No, url: str, coletado_em: str) -> dict:
    return {
        "norma": textos.NORMA_CTB,
        "dispositivo": no.rotulo,
        "fonte": textos.FONTE,
        "url": url,
        "coletado_em": coletado_em,
    }
