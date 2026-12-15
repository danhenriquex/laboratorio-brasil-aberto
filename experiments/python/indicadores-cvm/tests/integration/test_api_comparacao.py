"""US3: comparação com a Selic e o IPCA do ano, pelo E2 simulado (FR-014–FR-017; SC-001, SC-008)."""

from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from indicadores_cvm.api import criar_app
from indicadores_cvm.config import Configuracao
from tests.conftest import RelogioFalso
from tests.contrato import validar_resposta
from tests.e2_simulado import servir_e2, url_observacoes
from tests.palavras_proibidas import palavras_proibidas_em

ROTA = "/v1/empresas/{codigo_cvm}/indicadores"


@pytest.fixture
def e2():
    with respx.mock(assert_all_mocked=False, assert_all_called=False) as roteador:
        roteador.route(host="testserver").pass_through()
        yield roteador


def cliente_em(base_fixtures, relogio):
    return TestClient(criar_app(Configuracao(dados=base_fixtures), relogio=relogio))


def pedir(cliente, codigo, consulta):
    r = cliente.get(f"/v1/empresas/{codigo}/indicadores{consulta}")
    validar_resposta("GET", ROTA, r)
    return r


def pct(x: float) -> str:
    return str(Decimal(repr(x * 100)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def test_magalu_com_selic_e_ipca(e2, base_fixtures, relogio):
    servir_e2(e2, 2023, 2024)
    with cliente_em(base_fixtures, relogio) as c:
        r = pedir(c, "022470", "?inicio=2023&fim=2024&comparar=true")
    assert r.status_code == 200
    ano = r.json()["dados"]["anos"][1]
    comparacao = ano["comparacao"]
    assert (comparacao["selic_ano"], comparacao["ipca_ano"]) == ("10.89", "4.83")
    # receita 2024 38038068 / receita do comparativo 36768149 − 1; real = (1 + nominal) / 1,0483 − 1
    nominal = 38038068 / 36768149 - 1
    assert comparacao["crescimento_real_receita"] == pct((1 + nominal) / 1.0483 - 1) == "-1.31"
    # lucro de 2023 negativo (−979104): o crescimento nominal é nulo, e o real também
    assert ano["indicadores"]["crescimento_lucro"]["valor"] is None
    assert comparacao["crescimento_real_lucro"] is None
    assert comparacao["meta"]["series"] == ["4390", "13522"]
    assert comparacao["meta"]["desatualizado"] is False
    assert ano["motivo_comparacao"] is None
    assert r.json()["dados"]["anos"][0]["comparacao"]["selic_ano"] == "13.03"


def test_ano_nao_fechado(e2, base_fixtures):
    relogio = RelogioFalso(datetime(2024, 12, 15, 15, 0, tzinfo=UTC))
    servir_e2(e2, 2024, 2024, anos=(2024,), meses_selic=11)
    with cliente_em(base_fixtures, relogio) as c:
        ano = pedir(c, "022470", "?inicio=2024&fim=2024&comparar=true").json()["dados"]["anos"][0]
    assert ano["situacao"] == "entregue"
    assert (ano["comparacao"], ano["motivo_comparacao"]) == (None, "ano-nao-fechado")


def test_sem_comparar_nao_consulta_o_e2(e2, base_fixtures, relogio):
    rota = e2.route(host="127.0.0.1").mock(side_effect=httpx.ConnectError("não deveria consultar"))
    with cliente_em(base_fixtures, relogio) as c:
        ano = pedir(c, "022470", "?inicio=2024&fim=2024").json()["dados"]["anos"][0]
    assert (ano["comparacao"], ano["motivo_comparacao"]) == (None, "nao-pedida")
    assert rota.call_count == 0


def test_e2_fora_os_indicadores_saem(e2, base_fixtures, relogio):
    for codigo in ("4390", "13522"):
        e2.get(url_observacoes(codigo)).mock(side_effect=httpx.ConnectError("recusada"))
    with cliente_em(base_fixtures, relogio) as c:
        r = pedir(c, "022470", "?inicio=2023&fim=2024&comparar=true")
    assert r.status_code == 200
    for ano in r.json()["dados"]["anos"]:
        assert ano["indicadores"]["margem_liquida"]["valor"] is not None
        assert (ano["comparacao"], ano["motivo_comparacao"]) == (None, "e2-indisponivel")


def test_ano_sem_resultado_nao_e_comparado(e2, base_fixtures, relogio):
    # a CPX só entregou 2024: o E2 é consultado só para os anos entregues
    servir_e2(e2, 2024, 2024)
    with cliente_em(base_fixtures, relogio) as c:
        anos = pedir(c, "027839", "?inicio=2023&fim=2024&comparar=true").json()["dados"]["anos"]
    assert (anos[0]["situacao"], anos[0]["comparacao"], anos[0]["motivo_comparacao"]) == (
        "nao_entregue", None, "ano-sem-resultado",
    )
    assert anos[1]["comparacao"]["selic_ano"] == "10.89"


def test_sem_juizo_de_valor(e2, base_fixtures, relogio):
    servir_e2(e2, 2023, 2024)
    with cliente_em(base_fixtures, relogio) as c:
        for codigo in ("022470", "009512", "020478"):
            assert palavras_proibidas_em(pedir(c, codigo, "?inicio=2023&fim=2024&comparar=true").text) == []
