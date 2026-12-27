"""O comando `sintetico` de ponta a ponta com o banco falso (T017 do S1; research R10): carga, espaço, memória e latência."""

from __future__ import annotations

import json

from rag_trilha.__main__ import main
from tests.banco_falso import fabrica
from tests.integration.test_rodada_banco import EXATO, _configuracao
from tests.integration.test_rodada_busca import projeto  # noqa: F401 (fixture do pytest)


def _registro(pasta, nome, n):
    return json.loads((pasta / "bancos" / "sinteticos" / f"{nome}--{n}.json").read_text(encoding="utf-8"))


def test_o_sintetico_carrega_mede_e_grava(projeto, capsys):  # noqa: F811
    estado = {}
    _configuracao(projeto, "banco", EXATO)
    assert main(["sintetico", "banco", "--n", "300", "--dimensao", "16", "--consultas", "12"], fabrica_banco=fabrica(estado)) == 0
    saida = capsys.readouterr().out
    assert "sintético de 300 vetores em 16 dimensões no pgvector (exato)" in saida
    assert "latência no cliente: p50" in saida and "busca exata em NumPy: p50" in saida
    registro = _registro(projeto, "banco", 300)
    assert registro["configuracao"] == "banco" and registro["n"] == 300 and registro["dimensao"] == 16
    assert registro["semente"] == 18 and registro["consultas"] == 12
    assert registro["carga"]["vetores"]["no_banco"] == 300
    assert set(registro["carga"]) >= {"tempo_carga_s", "tempo_indice_s", "espaco_bytes", "memoria_repouso_mb", "indice"}
    assert set(registro["latencia_cliente_ms"]) == {"p50", "p95"} and set(registro["latencia_numpy_ms"]) == {"p50", "p95"}
    assert registro["latencia_no_banco_ms"] is None  # o falso não informa
    assert registro["vizinhos_devolvidos"] == {"menor": 100, "mediana": 100}
    # a carga sintética fica marcada no banco: a rodada do conjunto recusa até a carga de verdade voltar
    assert estado["pgvector"]["configuracao"] == "banco--sintetico-300"
    assert estado["consultas"] == 12 + 5  # as medidas e o aquecimento


def test_o_sintetico_registra_a_latencia_no_banco_quando_ele_informa(projeto):  # noqa: F811
    _configuracao(projeto, "banco", EXATO)
    assert main(["sintetico", "banco", "--n", "200", "--dimensao", "8", "--consultas", "6"],
                fabrica_banco=fabrica({}, latencia_no_banco=2.0)) == 0
    assert _registro(projeto, "banco", 200)["latencia_no_banco_ms"] == {"p50": 2.0, "p95": 2.0}


def test_o_sintetico_recusa_a_configuracao_sem_banco(projeto, capsys):  # noqa: F811
    _configuracao(projeto, "sem-banco")
    assert main(["sintetico", "sem-banco", "--n", "100"], fabrica_banco=fabrica({})) == 2
    assert "a configuração sem-banco não usa banco" in capsys.readouterr().err
