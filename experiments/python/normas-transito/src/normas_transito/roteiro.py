"""Roteiro "acidente de trânsito": a curadoria registrada em `curadoria/roteiro-acidente.json`, montada com o texto
vigente da compilação na hora da resposta (US3; data-model "Roteiro").

A lista de dispositivos e os motivos são escolha registrada de uma pessoa; o texto, o estado e as alterações vêm
sempre da compilação. Um item que não existe na compilação derruba a montagem com uma mensagem clara: o roteiro
não sai pela metade.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from normas_transito import dispositivos
from normas_transito.erros import NaoEncontrado
from normas_transito.leitura import Compilacao

CURADORIA = Path(__file__).resolve().parents[2] / "curadoria"
ARQUIVO_ROTEIRO = CURADORIA / "roteiro-acidente.json"
TEMAS = {"acidente-de-transito": ARQUIVO_ROTEIRO}


class ErroCuradoria(Exception):
    """A curadoria cita um dispositivo que a compilação não tem."""


def carregar_roteiro(arquivo: Path = ARQUIVO_ROTEIRO) -> dict:
    return json.loads(arquivo.read_text(encoding="utf-8"))


def montar_roteiro(roteiro: dict, compilacao: Compilacao, coleta: date, url: str, coletado_em: str) -> dict:
    assuntos = []
    for assunto in roteiro["assuntos"]:
        itens = []
        for item in assunto["itens"]:
            alvo = dispositivos.pedido("ctb", item["dispositivo"])
            try:
                no = dispositivos.buscar(compilacao, alvo)
            except NaoEncontrado as erro:
                raise ErroCuradoria(
                    f"o item {alvo.rotulo} da curadoria do roteiro {roteiro['tema']} não existe na compilação"
                ) from erro
            itens.append(
                {
                    "motivo": item["motivo"],
                    "dispositivo": dispositivos.serializar(no, coleta),
                    "citacao": dispositivos.citacao(no, url, coletado_em),
                }
            )
        assuntos.append({"nome": assunto["nome"], "itens": itens})
    return {
        "tema": roteiro["tema"],
        "titulo": roteiro["titulo"],
        "nota_terminologia": roteiro["nota_terminologia"],
        "revisado_em": roteiro["revisado_em"],
        "assuntos": assuntos,
    }
