import json

from tests.conftest import CAMARA, ler_fixture
from tests.integration.conftest import assert_problema

MODELO = "/v1/proposicoes"


def _url(filtros: str, pagina: int, itens: int = 100) -> str:
    return f"{CAMARA}/proposicoes?{filtros}&pagina={pagina}&itens={itens}&ordem=DESC&ordenarPor=id"


def _ids(fixture):
    return [p["id"] for p in json.loads(ler_fixture(fixture))["dados"]]


def test_identificacao_usual(pedir, mock_fonte):
    from tests.conftest import resposta_camara

    rota = mock_fonte.get(_url("siglaTipo=PL&numero=2630&ano=2020", 1)).mock(
        return_value=resposta_camara("busca-pl-2630-2020.json", total=1)
    )
    r = pedir("/v1/proposicoes?tipo=PL&numero=2630&ano=2020", MODELO)
    assert r.status_code == 200 and rota.call_count == 1
    corpo = r.json()
    assert corpo["paginacao"] == {"pagina": 1, "itens": 100, "total": 1, "paginas": 1}
    item = corpo["dados"][0]
    assert item == {
        "id": 2256735,
        "tipo": "PL",
        "numero": 2630,
        "ano": 2020,
        "identificacao": "PL 2630/2020",
        "ementa": "Institui a Lei Brasileira de Liberdade, Responsabilidade e Transparência na Internet.",
        "data_apresentacao": "2020-07-03T16:28:00",
    }


def test_us1_cenario_5_identificacao_com_duas_candidatas(pedir, mock_fonte):
    from tests.conftest import resposta_camara

    mock_fonte.get(_url("siglaTipo=PEC&numero=45&ano=2019", 1)).mock(
        return_value=resposta_camara("busca-pec-45-2019.json", total=2)
    )
    dados = pedir("/v1/proposicoes?tipo=PEC&numero=45&ano=2019", MODELO).json()["dados"]
    assert [d["id"] for d in dados] == [2196833, 2403910]
    assert [d["data_apresentacao"][:4] for d in dados] == ["2019", "2023"]


def test_cenario_2_paginas_de_outro_tamanho(pedir, mock_fonte):
    from tests.conftest import resposta_camara

    p1 = mock_fonte.get(_url("siglaTipo=PL&ano=2020", 1)).mock(
        return_value=resposta_camara("busca-pl-2020-pagina-1.json", total=4757)
    )
    p2 = mock_fonte.get(_url("siglaTipo=PL&ano=2020", 2)).mock(
        return_value=resposta_camara("busca-pl-2020-pagina-2.json", total=4757)
    )
    corpo = pedir("/v1/proposicoes?tipo=PL&ano=2020&itens=30&pagina=4", MODELO).json()
    fonte = _ids("busca-pl-2020-pagina-1.json") + _ids("busca-pl-2020-pagina-2.json")
    assert [d["id"] for d in corpo["dados"]] == fonte[90:120]
    assert corpo["paginacao"] == {"pagina": 4, "itens": 30, "total": 4757, "paginas": 159}
    assert len(corpo["meta"]["consultas"]) == 2
    # a página 5 do consumidor (posições 120 a 149) cai na página 2 da fonte, que já está guardada
    corpo5 = pedir("/v1/proposicoes?tipo=PL&ano=2020&itens=30&pagina=5", MODELO).json()
    assert [d["id"] for d in corpo5["dados"]] == fonte[120:150]
    assert (p1.call_count, p2.call_count) == (1, 1)


def test_cenario_3_alem_do_fim_com_total_real(pedir, mock_fonte):
    from tests.conftest import resposta_camara

    mock_fonte.get(_url("siglaTipo=PL&ano=2020", 999)).mock(return_value=resposta_camara("busca-alem-do-fim.json", total=0))
    total = mock_fonte.get(_url("siglaTipo=PL&ano=2020", 1, itens=1)).mock(
        return_value=resposta_camara("busca-pl-2630-2020.json", total=4757)
    )
    corpo = pedir("/v1/proposicoes?tipo=PL&ano=2020&pagina=999", MODELO).json()
    assert corpo["dados"] == [] and total.call_count == 1
    assert corpo["paginacao"] == {"pagina": 999, "itens": 100, "total": 4757, "paginas": 48}


def test_busca_sem_resultado_na_primeira_pagina(pedir, mock_fonte):
    from tests.conftest import resposta_camara

    mock_fonte.get(_url("siglaTipo=PL&ano=1800", 1)).mock(return_value=resposta_camara("busca-alem-do-fim.json", total=0))
    corpo = pedir("/v1/proposicoes?tipo=PL&ano=1800", MODELO).json()
    assert corpo["dados"] == [] and corpo["paginacao"]["total"] == 0 and len(mock_fonte.calls) == 1


def test_cenario_4_entradas_invalidas_nao_consultam(pedir, mock_fonte):
    for query in ("", "?numero=2630", "?tipo=XYZ", "?ano=2020&itens=0", "?ano=2020&itens=101", "?ano=2020&pagina=0", "?ano=2027"):
        corpo = assert_problema(pedir(f"/v1/proposicoes{query}", MODELO), 400, "entrada-invalida")
        assert corpo["detail"]
    assert len(mock_fonte.calls) == 0


def test_cenario_5_palavra_chave_codificada(pedir, mock_fonte):
    from tests.conftest import resposta_camara

    rota = mock_fonte.get(_url("keywords=not%C3%ADcia%20falsa", 1)).mock(
        return_value=resposta_camara("busca-palavra-chave.json", total=8)
    )
    r = pedir("/v1/proposicoes?palavra_chave=notícia falsa", MODELO)
    assert r.status_code == 200 and rota.call_count == 1
    assert r.json()["paginacao"]["total"] == 8
