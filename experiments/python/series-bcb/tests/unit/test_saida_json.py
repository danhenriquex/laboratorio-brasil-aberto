import json
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from series_bcb.erros import RespostaInesperada
from series_bcb.saida_json import RespostaJSON, para_json


def _texto(conteudo) -> str:
    return RespostaJSON(conteudo).body.decode()


def test_decimal_sai_como_numero_exato():
    assert _texto({"v": Decimal("0.82")}) == '{"v":0.82}'
    assert _texto({"v": Decimal("15.00")}) == '{"v":15.0}'
    assert _texto({"v": Decimal("5.1715")}) == '{"v":5.1715}'
    assert _texto({"v": Decimal("-0.21")}) == '{"v":-0.21}'
    assert json.loads(_texto({"v": Decimal("13.7500")}))["v"] == 13.75


def test_decimal_inexato_e_recusado():
    with pytest.raises(RespostaInesperada):
        para_json({"v": Decimal("0.1234567890123456789")})


def test_datas_e_instantes():
    assert _texto({"d": date(2026, 12, 5)}) == '{"d":"2026-12-05"}'
    assert _texto({"t": datetime(2026, 12, 5, 15, 0, 0, 123000, tzinfo=UTC)}) == '{"t":"2026-12-05T15:00:00.123Z"}'
    assert _texto({"t": datetime(2026, 12, 5, 15, 0, 0, tzinfo=UTC)}) == '{"t":"2026-12-05T15:00:00.000Z"}'


def test_texto_sem_escape_de_acentos():
    assert _texto({"n": "Banco Central do Brasil — SGS"}) == '{"n":"Banco Central do Brasil — SGS"}'
