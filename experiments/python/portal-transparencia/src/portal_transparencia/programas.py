"""Catálogo dos programas sociais consultados em `/beneficios` (research.md, R6).

São as 11 rotas agregadas por município da API de dados, sem as de beneficiário (por CPF ou NIS) e sem as marcadas
como obsoletas. A ordem é fixa e é a da resposta. O serviço não guarda a vigência de cada programa: um programa fora
de vigência vem com `publicado: false`.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Programa:
    id: str
    nome: str
    rota_fonte: str

    def para_dict(self) -> dict[str, str]:
        return {"id": self.id, "nome": self.nome, "rota_fonte": self.rota_fonte}


CATALOGO: tuple[Programa, ...] = (
    Programa("novo-bolsa-familia", "Novo Bolsa Família", "/novo-bolsa-familia-por-municipio"),
    Programa("bolsa-familia", "Bolsa Família", "/bolsa-familia-por-municipio"),
    Programa("auxilio-brasil", "Auxílio Brasil", "/auxilio-brasil-por-municipio"),
    Programa("auxilio-emergencial", "Auxílio Emergencial", "/auxilio-emergencial-por-municipio"),
    Programa("bpc", "Benefício de Prestação Continuada", "/bpc-por-municipio"),
    Programa("garantia-safra", "Garantia-Safra", "/safra-por-municipio"),
    Programa("seguro-defeso", "Seguro Defeso", "/seguro-defeso-por-municipio"),
    Programa("peti", "Programa de Erradicação do Trabalho Infantil", "/peti-por-municipio"),
    Programa("pe-de-meia", "Pé-de-Meia", "/pe-de-meia-por-municipio"),
    Programa("gas-do-povo", "Gás do Povo", "/gas-do-povo-por-municipio"),
    Programa("auxilio-reconstrucao", "Auxílio Reconstrução", "/auxilio-reconstrucao-por-municipio"),
)

_POR_ID = {p.id: p for p in CATALOGO}


def por_id(id_: str) -> Programa:
    """O programa do catálogo; `KeyError` se não existir."""
    return _POR_ID[id_]
