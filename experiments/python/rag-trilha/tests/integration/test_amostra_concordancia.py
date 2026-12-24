"""`amostra` e `concordancia` pela linha de comando, sobre uma rodada com modelos simulados (T033)."""

from __future__ import annotations

import json
import re

from rag_trilha.__main__ import main
from tests.integration.test_rodada_busca import _fabrica, indexado, projeto  # noqa: F401 (fixture)
from tests.integration.test_rodada_completa import ChamadaFalsa, _fabrica_modelo, _rodada, completa  # noqa: F401


def _rodar_completa():
    assert main(["rodar", "teste"], fabrica_embedding=_fabrica, fabrica_modelo=_fabrica_modelo(ChamadaFalsa())) == 0


def test_amostra_e_concordancia(completa, capsys):  # noqa: F811
    _rodar_completa()
    pasta, _ = _rodada(completa)

    assert main(["amostra", pasta.name, "--semente", "3"]) == 0
    amostra = pasta / "amostra.md"
    texto = amostra.read_text(encoding="utf-8")
    assert "semente 3" in texto and texto.count("\n## ") == 5  # só 5 perguntas aprovadas: entram todas

    # não sobrescreve o julgamento de quem estuda
    assert main(["amostra", pasta.name]) == 2
    assert "já existe" in capsys.readouterr().err

    # em branco, recusa
    assert main(["concordancia", pasta.name]) == 2
    assert "preencha" in capsys.readouterr().err

    amostra.write_text(re.sub(r"^(- [a-z_]+:) $", r"\1 sim", texto, flags=re.M), encoding="utf-8")
    assert main(["concordancia", pasta.name]) == 0
    resultado = json.loads((pasta / "concordancia.json").read_text(encoding="utf-8"))
    assert resultado["semente"] == 3 and resultado["respostas"] == 5
    assert resultado["geral"]["acordo"] == 1.0 and resultado["geral"]["juiz_vale"] is True
    assert "o juiz vale" in capsys.readouterr().out


def test_recusa_rodada_so_de_busca(indexado, capsys):  # noqa: F811
    projeto = indexado
    assert main(["rodar", "teste", "--so-busca"], fabrica_embedding=_fabrica) == 0
    (pasta,) = list((projeto / "rodadas").iterdir())
    assert main(["amostra", pasta.name]) == 2
    assert "só de busca" in capsys.readouterr().err
    assert main(["concordancia", pasta.name]) == 2


def test_recusa_rodada_que_nao_existe(projeto, capsys):  # noqa: F811
    assert main(["amostra", "nao-existe"]) == 2
    assert "não encontrada" in capsys.readouterr().err
