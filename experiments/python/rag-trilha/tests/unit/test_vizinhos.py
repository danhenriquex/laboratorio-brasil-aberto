"""Os vizinhos em comum com a busca exata e os vizinhos devolvidos (T004 do S1; data-model "A rodada")."""

from __future__ import annotations

import pytest

from rag_trilha.banco.medidas import resumo_devolvidos, vizinhos_em_comum

EXATO = [f"d{i}" for i in range(100)]


def test_os_mesmos_vizinhos_dao_1():
    assert vizinhos_em_comum(EXATO, EXATO, 30) == 1.0
    assert vizinhos_em_comum(EXATO, EXATO, 100) == 1.0


def test_conta_por_conjunto_e_nao_por_ordem():
    trocado = EXATO[:30][::-1] + EXATO[30:]
    assert vizinhos_em_comum(trocado, EXATO, 30) == 1.0


def test_um_vizinho_trocado_nos_30():
    banco = EXATO[:29] + ["outro"] + EXATO[30:]
    assert vizinhos_em_comum(banco, EXATO, 30) == pytest.approx(29 / 30)
    # nos 100, o d29 que saiu dos 30 não volta: 99 dos 100
    assert vizinhos_em_comum(banco, EXATO, 100) == pytest.approx(99 / 100)


def test_o_que_o_banco_nao_devolveu_conta_como_perdido():
    # o caso do ef_search do pgvector: 40 devolvidos de 100 pedidos
    assert vizinhos_em_comum(EXATO[:40], EXATO, 30) == 1.0
    assert vizinhos_em_comum(EXATO[:40], EXATO, 100) == pytest.approx(0.4)


def test_os_devolvidos_menor_e_mediana():
    assert resumo_devolvidos([100, 100, 40, 100]) == {"menor": 40, "mediana": 100}
    assert resumo_devolvidos([40, 60]) == {"menor": 40, "mediana": 50}


def test_a_memoria_do_docker_stats_em_mb():
    from rag_trilha.banco.medidas import megabytes_do_docker, memoria_do_conteiner

    assert megabytes_do_docker("100MiB / 7.6GiB") == 104.9
    assert megabytes_do_docker("1.5GiB / 7.6GiB") == 1610.6

    class _Resultado:
        def __init__(self, codigo, saida):
            self.returncode, self.stdout = codigo, saida

    chamadas = []

    def executar(comando, **_):
        chamadas.append(comando)
        return _Resultado(0, "100MiB / 7.6GiB\n")

    assert memoria_do_conteiner("qdrant", executar=executar) == 104.9
    assert chamadas[0][-1] == "rag-trilha-s1-qdrant-1"
    assert memoria_do_conteiner("qdrant", executar=lambda *a, **k: _Resultado(1, "")) is None


def test_o_empate_de_arredondamento_na_fronteira_nao_conta_como_perda():
    # o caso da T007: o banco troca, na posição 30, um vizinho por outro com a nota 1 ULP do float32 abaixo
    from rag_trilha.banco.medidas import TOLERANCIA_EMPATE

    notas = {d: 1.0 - i * 0.001 for i, d in enumerate(EXATO)}
    notas["empatado"] = notas["d29"] - 6e-8
    notas["longe"] = notas["d29"] - 1e-3
    banco = EXATO[:29] + ["empatado"]
    assert vizinhos_em_comum(banco, EXATO, 30) == pytest.approx(29 / 30)  # cru
    assert vizinhos_em_comum(banco, EXATO, 30, notas, TOLERANCIA_EMPATE) == 1.0
    # um vizinho de verdade mais longe continua sendo perda
    assert vizinhos_em_comum(EXATO[:29] + ["longe"], EXATO, 30, notas, TOLERANCIA_EMPATE) == pytest.approx(29 / 30)
    # repetido não conta duas vezes
    assert vizinhos_em_comum(EXATO[:29] + ["d0"], EXATO, 30, notas, TOLERANCIA_EMPATE) == pytest.approx(29 / 30)
    assert TOLERANCIA_EMPATE == 1e-6


def test_o_espaco_conta_os_blocos_ocupados_e_nao_o_tamanho_aparente(tmp_path):
    from rag_trilha.banco.medidas import tamanho_do_diretorio

    (tmp_path / "cheio.bin").write_bytes(b"x" * 100_000)
    with (tmp_path / "esparso.bin").open("wb") as f:  # como o WAL do Qdrant: 32 MB aparentes, quase nada ocupado
        f.truncate(32 * 1024 * 1024)
    tamanho = tamanho_do_diretorio(tmp_path)
    assert 100_000 <= tamanho < 1_000_000
