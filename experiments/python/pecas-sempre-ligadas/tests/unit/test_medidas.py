import json
from datetime import UTC, datetime

import pytest

from pecas.medidas import Medida, gravar


def medida(**mudancas):
    base = dict(
        peca="keycloak", grandeza="memoria_max_mb", valor=420.0, estatistica="max", repeticoes=1,
        limite_memoria_mb=768, configuracao={"versao": "26.8.3"}, metodo="cgroup a cada 1 s",
        medido_em=datetime(2026, 12, 18, 17, 0, tzinfo=UTC),
    )
    base.update(mudancas)
    return Medida(**base)


def test_valor_negativo_e_recusado():
    with pytest.raises(ValueError, match="valor"):
        medida(valor=-1.0)


def test_repeticoes_minimas():
    with pytest.raises(ValueError, match="repeticoes"):
        medida(repeticoes=0)
    with pytest.raises(ValueError, match="FR-001"):
        medida(grandeza="partida_s", estatistica="mediana", repeticoes=2)
    with pytest.raises(ValueError, match="SC-003"):
        medida(peca="postgres", grandeza="latencia_ms", estatistica="p95", repeticoes=99, limite_memoria_mb=None)


def test_keycloak_exige_limite_de_memoria():
    with pytest.raises(ValueError, match="limite_memoria_mb"):
        medida(limite_memoria_mb=None)


def test_postgres_nao_exige_limite():
    assert medida(peca="postgres", grandeza="tamanho_banco_mb", estatistica="unica", limite_memoria_mb=None)


def test_medido_em_precisa_ser_utc():
    with pytest.raises(ValueError, match="UTC"):
        medida(medido_em=datetime(2026, 12, 18, 17, 0))


def test_grava_json_com_todos_os_campos(tmp_path):
    caminho = gravar([medida()], tmp_path / "m.json", ambiente={})
    dados = json.loads(caminho.read_text())
    assert dados[0]["valor"] == 420.0
    assert dados[0]["medido_em"] == "2026-12-18T17:00:00+00:00"
    assert dados[0]["limite_memoria_mb"] == 768


def test_recusa_gravar_senha_do_ambiente(tmp_path):
    vazada = medida(configuracao={"versao": "26.8.3", "obs": "senha s3cr3t-xyz"})
    with pytest.raises(ValueError, match="segredo"):
        gravar([vazada], tmp_path / "m.json", ambiente={"CONTA_ADMIN_SENHA": "s3cr3t-xyz", "OUTRA": "s3cr3t-xyz"})
    assert not (tmp_path / "m.json").exists()
