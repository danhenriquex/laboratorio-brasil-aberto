"""US1: indicadores anuais de uma empresa e o catálogo, sobre a base das fixtures."""

import pytest

from indicadores_cvm.base import GerenciadorBase
from tests.integration.conftest import assert_problema
from tests.palavras_proibidas import palavras_proibidas_em

ROTA = "/v1/empresas/{codigo_cvm}/indicadores"


def indicadores(pedir, codigo, consulta=""):
    return pedir("GET", f"/v1/empresas/{codigo}/indicadores{consulta}", ROTA)


def test_petrobras_2023_e_2024(pedir_com_base):
    r = indicadores(pedir_com_base, "009512", "?inicio=2023&fim=2024")
    assert r.status_code == 200
    corpo = r.json()
    dados = corpo["dados"]
    assert dados["empresa"] == {"codigo_cvm": "009512", "cnpj": "33000167000101",
                                "nome": "PETRÓLEO BRASILEIRO S.A. - PETROBRAS"}
    assert (dados["inicio"], dados["fim"]) == (2023, 2024)
    assert [a["ano"] for a in dados["anos"]] == [2023, 2024]
    ano_2024 = dados["anos"][1]
    assert ano_2024["situacao"] == "entregue"
    assert ano_2024["valores"]["receita_liquida"]["valor"] == "490829000000.00"
    assert ano_2024["valores"]["patrimonio_controladores"]["valor"] == "366006000000.00"
    assert ano_2024["valores"]["divida_bruta"]["valor"] == "373467000000.00"
    # 37009000 / 490829000 = 0,075401... → 7,54%
    assert ano_2024["indicadores"]["margem_liquida"] == {"valor": "7.54", "unidade": "%", "motivo": None}
    # 36606000 / ((380441000 + 366006000) / 2) = 0,098081... → 9,81%
    assert ano_2024["indicadores"]["roe"]["valor"] == "9.81"
    # (373467000 − 46651000) / 367514000 = 0,889262... → 0,89
    assert ano_2024["indicadores"]["divida_liquida_sobre_pl"]["valor"] == "0.89"
    # 135212000 / 194808000 = 0,694078... → 0,69
    assert ano_2024["indicadores"]["liquidez_corrente"]["valor"] == "0.69"
    documento = ano_2024["documento"]
    assert (documento["versao"], documento["data_entrega"], documento["demonstracao"]) == (1, "2025-02-26", "consolidada")
    assert documento["link"].endswith("NumeroSequencialDocumento=145077")
    assert dados["anos"][0]["documento"]["versao"] == 2
    assert [p["id"] for p in dados["premissas"]][0] == "consolidada-quando-existe"
    assert [a["ano"] for a in corpo["meta"]["arquivos"]] == [2023, 2024]
    assert corpo["meta"]["licenca"] == "Open Database License (ODbL)"


def test_codigo_com_e_sem_zeros(cliente_com_base):
    a = cliente_com_base.get("/v1/empresas/9512/indicadores?inicio=2023&fim=2024")
    b = cliente_com_base.get("/v1/empresas/009512/indicadores?inicio=2023&fim=2024")
    assert a.status_code == b.status_code == 200
    assert a.json() == b.json()


def test_anos_nao_carregados_no_intervalo(pedir_com_base):
    anos = indicadores(pedir_com_base, "009512", "?inicio=2020&fim=2024").json()["dados"]["anos"]
    assert [(a["ano"], a["situacao"]) for a in anos] == [
        (2020, "nao_carregado"), (2021, "nao_carregado"), (2022, "nao_carregado"),
        (2023, "entregue"), (2024, "entregue"),
    ]


def test_nenhum_ano_carregado(pedir_com_base):
    corpo = assert_problema(indicadores(pedir_com_base, "009512", "?inicio=2015&fim=2016"), 404, "ano-nao-carregado")
    assert corpo["anos"] == [2015, 2016]


def test_intervalo_padrao_do_ultimo_ano_carregado(pedir_com_base):
    dados = indicadores(pedir_com_base, "009512").json()["dados"]
    assert (dados["inicio"], dados["fim"]) == (2020, 2024)


def test_empresa_sem_documento_num_ano_carregado(pedir_com_base):
    anos = indicadores(pedir_com_base, "027839", "?inicio=2023&fim=2024").json()["dados"]["anos"]
    assert [(a["ano"], a["situacao"]) for a in anos] == [(2023, "nao_entregue"), (2024, "entregue")]


def test_empresa_inexistente(pedir_com_base):
    assert_problema(indicadores(pedir_com_base, "999999", "?inicio=2023&fim=2024"), 404, "nao-encontrado")


@pytest.mark.parametrize(("codigo", "consulta", "campo"), [
    ("abc", "", "codigo_cvm"),
    ("1234567", "", "codigo_cvm"),
    ("009512", "?inicio=2009", "inicio"),
    ("009512", "?fim=2027", "fim"),
    ("009512", "?inicio=2024&fim=2020", "inicio"),
    ("009512", "?comparar=sim", "comparar"),
])
def test_entradas_invalidas_sem_abrir_a_base(pedir_com_base, monkeypatch, codigo, consulta, campo):
    def nao_abrir(self):
        raise AssertionError("a base não deveria ser aberta")

    monkeypatch.setattr(GerenciadorBase, "atual", nao_abrir)
    corpo = assert_problema(indicadores(pedir_com_base, codigo, consulta), 400, "entrada-invalida")
    assert [e["campo"] for e in corpo["erros"]] == [campo]


def test_catalogo_sem_base(pedir):
    r = pedir("GET", "/v1/indicadores")
    assert r.status_code == 200
    dados = r.json()["dados"]
    assert len(dados["valores"]) == 14 and len(dados["indicadores"]) == 8


def test_indicadores_com_base_vazia_e_ano_nao_carregado(pedir):
    corpo = assert_problema(indicadores(pedir, "009512", "?inicio=2023&fim=2024"), 404, "ano-nao-carregado")
    assert corpo["anos"] == [2023, 2024]


def test_saude_com_base(pedir_com_base):
    assert pedir_com_base("GET", "/health").json() == {"status": "ok", "base_carregada": True}


def test_nenhuma_resposta_tem_juizo_de_valor(cliente_com_base):
    for caminho in ("/v1/indicadores", *(f"/v1/empresas/{c}/indicadores?inicio=2023&fim=2024"
                                         for c in ("009512", "001023", "020478", "022470"))):
        assert palavras_proibidas_em(cliente_com_base.get(caminho).text) == [], caminho


def test_margem_bruta_da_weg_e_do_banco(pedir_com_base):
    """O indicador novo da US5: resultado bruto (DRE 3.03) sobre a receita, só no plano geral."""
    weg = indicadores(pedir_com_base, "5410", "?inicio=2024&fim=2024").json()["dados"]["anos"][0]
    # 12813845 / 37986941 = 0,337322... → 33,73%
    assert weg["indicadores"]["margem_bruta"] == {"valor": "33.73", "unidade": "%", "motivo": None}
    assert weg["valores"]["resultado_bruto"]["valor"] == "12813845000.00"
    banco = indicadores(pedir_com_base, "1023", "?inicio=2024&fim=2024").json()["dados"]["anos"][0]
    assert banco["indicadores"]["margem_bruta"]["motivo"] == "nao-se-aplica-ao-formato"
    assert banco["valores"]["resultado_bruto"]["motivo"] == "nao-se-aplica-ao-formato"


def test_giro_do_ativo_da_weg_e_do_banco(pedir_com_base):
    """O indicador novo do E11 (US3): receita sobre o ativo total, só no plano geral."""
    weg = indicadores(pedir_com_base, "5410", "?inicio=2024&fim=2024").json()["dados"]["anos"][0]
    # 37986941 / 41489701 = 0,91557... → 0.92
    assert weg["indicadores"]["giro_do_ativo"] == {"valor": "0.92", "unidade": "razao", "motivo": None}
    banco = indicadores(pedir_com_base, "1023", "?inicio=2024&fim=2024").json()["dados"]["anos"][0]
    assert banco["indicadores"]["giro_do_ativo"] == {"valor": None, "unidade": "razao",
                                                     "motivo": "nao-se-aplica-ao-formato"}
