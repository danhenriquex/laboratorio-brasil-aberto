"""Resumo por partido a partir dos votos individuais, e orientações como publicadas (research.md, R7).

- O resumo conta os votos pelo partido registrado no voto; as contagens somam o total por construção (FR-006).
- Um partido só recebe `orientacao` quando a Câmara publica uma orientação desse partido (`codTipoLideranca = P`).
  Orientações de blocos, federações e lideranças vêm à parte e não são atribuídas aos partidos (FR-008;
  Constituição III: a fonte não informa a composição do bloco na votação).
- Sobre deputados, só id, nome, partido e UF (FR-022).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from proposicoes_camara.dominio import normalizar_orientacao, normalizar_voto
from proposicoes_camara.erros import RespostaInesperada

TIPOS_DE_VOTO = ("sim", "nao", "abstencao", "obstrucao", "artigo_17", "outro")
_TIPO_DE_LIDERANCA = {"P": "partido", "B": "bloco_federacao_ou_lideranca"}


def _texto(valor: Any, campo: str) -> str:
    if not isinstance(valor, str) or not valor.strip():
        raise RespostaInesperada(f"um voto veio sem {campo}")
    return valor.strip()


def votos_individuais(votos: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Os votos com os campos mínimos, em ordem de nome e id. Deputado repetido é resposta inesperada."""
    lista = []
    vistos: set[int] = set()
    for voto in votos:
        deputado = voto.get("deputado_")
        if not isinstance(deputado, Mapping):
            raise RespostaInesperada("um voto veio sem o deputado")
        id_ = deputado.get("id")
        if not isinstance(id_, int) or isinstance(id_, bool) or id_ < 1:
            raise RespostaInesperada("um voto veio sem o identificador do deputado")
        if id_ in vistos:
            raise RespostaInesperada("a Câmara registrou o mesmo deputado duas vezes na votação")
        vistos.add(id_)
        uf = _texto(deputado.get("siglaUf"), "UF")
        if len(uf) != 2 or not uf.isascii() or not uf.isupper():
            raise RespostaInesperada("um voto veio com a UF fora do formato")
        voto_fonte = _texto(voto.get("tipoVoto"), "o tipo de voto")
        lista.append(
            {
                "deputado_id": id_,
                "nome": _texto(deputado.get("nome"), "nome"),
                "partido": _texto(deputado.get("siglaPartido"), "partido"),
                "uf": uf,
                "voto": normalizar_voto(voto_fonte),
                "voto_fonte": voto_fonte,
            }
        )
    return sorted(lista, key=lambda v: (v["nome"].casefold(), v["deputado_id"]))


def orientacoes_publicadas(orientacoes: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    lista = []
    for item in orientacoes:
        tipo = _TIPO_DE_LIDERANCA.get(item.get("codTipoLideranca"))
        if tipo is None:
            raise RespostaInesperada("uma orientação veio com um tipo de liderança desconhecido")
        nome = item.get("siglaPartidoBloco")
        fonte = item.get("orientacaoVoto")
        if not isinstance(nome, str) or not nome.strip() or not isinstance(fonte, str):
            raise RespostaInesperada("uma orientação veio sem nome ou sem orientação")
        lista.append(
            {"nome": nome.strip(), "tipo": tipo, "orientacao": normalizar_orientacao(fonte), "orientacao_fonte": fonte.strip()}
        )
    return lista


def resumir(votos: Sequence[Mapping[str, Any]], orientacoes: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    individuais = votos_individuais(votos)
    publicadas = orientacoes_publicadas(orientacoes)
    if not individuais:
        return {"nominal": False, "total_votos": None, "resumo_por_partido": None, "orientacoes": publicadas}

    de_partido = {o["nome"]: o["orientacao"] for o in publicadas if o["tipo"] == "partido"}
    contagens: dict[str, dict[str, int]] = {}
    for voto in individuais:
        contagem = contagens.setdefault(voto["partido"], dict.fromkeys(TIPOS_DE_VOTO, 0))
        contagem[voto["voto"]] += 1
    resumo = [
        {"partido": partido, "votos": contagem, "total": sum(contagem.values()), "orientacao": de_partido.get(partido)}
        for partido, contagem in sorted(contagens.items(), key=lambda item: (item[0].casefold(), item[0]))
    ]
    return {"nominal": True, "total_votos": len(individuais), "resumo_por_partido": resumo, "orientacoes": publicadas}
