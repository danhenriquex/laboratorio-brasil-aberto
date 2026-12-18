"""Orientações de órgãos públicos sobre o tema, em `curadoria/orientacoes.json` (US4; data-model "Orientacao").

Cada orientação é uma cópia literal guardada, com órgão, endereço oficial e data da coleta, e sai rotulada como
`orientacao_orgao_publico`, separada do texto da lei. Os dispositivos que ela cita saem ao lado, com o texto vigente
da compilação. A `nota_divergencia` é escrita por uma pessoa na curadoria; o serviço não compara textos sozinho.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from normas_transito import dispositivos
from normas_transito.erros import NaoEncontrado
from normas_transito.leitura import Compilacao
from normas_transito.roteiro import CURADORIA, ErroCuradoria

ARQUIVO_ORIENTACOES = CURADORIA / "orientacoes.json"
TEMAS = {"acidente-de-transito": ARQUIVO_ORIENTACOES}


def dominio_oficial(url: str) -> bool:
    partes = urlsplit(url)
    host = (partes.hostname or "").lower()
    return partes.scheme == "https" and (host == "gov.br" or host.endswith(".gov.br"))


def carregar_orientacoes(arquivo: Path = ARQUIVO_ORIENTACOES) -> dict:
    return json.loads(arquivo.read_text(encoding="utf-8"))


def montar_orientacoes(
    curadoria: dict, compilacao: Compilacao, coleta: date, url: str, coletado_em: str
) -> list[dict]:
    orientacoes = []
    for o in curadoria["orientacoes"]:
        citados = []
        for parametros in o["dispositivos_citados"]:
            alvo = dispositivos.pedido("ctb", parametros)
            try:
                no = dispositivos.buscar(compilacao, alvo)
            except NaoEncontrado as erro:
                raise ErroCuradoria(
                    f"a orientação {o['titulo']} cita o {alvo.rotulo}, que não existe na compilação"
                ) from erro
            citados.append(
                {"dispositivo": dispositivos.serializar(no, coleta), "citacao": dispositivos.citacao(no, url, coletado_em)}
            )
        orientacoes.append(
            {
                "tipo": "orientacao_orgao_publico",
                "orgao": o["orgao"],
                "titulo": o["titulo"],
                "url": o["url"],
                "coletado_em": o["coletado_em"],
                "conferido_em": o["conferido_em"],
                "copia_guardada": True,
                "trecho": o["trecho"],
                "dispositivos_citados": citados,
                "nota_divergencia": o["nota_divergencia"],
            }
        )
    return orientacoes
