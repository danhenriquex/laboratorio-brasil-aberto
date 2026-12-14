"""Composição de um mês de transferências (data-model.md, MesTransferencias; research.md, R4 e R5)."""

import copy
from decimal import Decimal

import pytest

from portal_transparencia.dominio import montar_mes_transferencias
from portal_transparencia.erros import RespostaInesperada
from tests.conftest import fixture_json
from tests.contrato import schema_do_componente, validar_corpo

TIPOS = fixture_json("tipos-transferencia.json")
JP = fixture_json("transferencias-jp-202410.json")
CAMPOS_DO_ITEM = {"id", "tipo", "valor", "orgao", "tipo_favorecido", "favorecido", "funcao", "programa", "acao", "modalidade"}


def montar(itens, mes="2024-10"):
    mes_ = montar_mes_transferencias("2507507", mes, itens, TIPOS)
    validar_corpo(schema_do_componente("MesTransferencias"), mes_)
    return mes_


def test_joao_pessoa_total_e_tipos():
    m = montar(JP)
    assert m["municipio"] == {"codigo_ibge": "2507507"}
    assert m["mes"] == "2024-10"
    assert m["publicado"] is True
    assert m["total"] == "115250049.80"
    assert m["por_tipo"] == [
        {"id": 1, "nome": "Constitucionais e Royalties", "reconhecido": True, "total": "73910179.04", "itens": sum(1 for i in JP if i["tipoTransferencia"].startswith("Constitucionais"))},
        {"id": 2, "nome": "Legais, Voluntárias e Específicas", "reconhecido": True, "total": "41339870.76", "itens": sum(1 for i in JP if i["tipoTransferencia"].startswith("Legais"))},
    ]
    assert sum(t["itens"] for t in m["por_tipo"]) == 164


def test_somas_exatas():
    m = montar(JP)
    assert sum(Decimal(t["total"]) for t in m["por_tipo"]) == Decimal(m["total"])
    for tipo in m["por_tipo"]:
        assert sum(Decimal(i["valor"]) for i in m["itens"] if i["tipo"] == tipo["nome"]) == Decimal(tipo["total"])
    assert sum(Decimal(t["total"]) for t in m["por_tipo_favorecido"]) == Decimal(m["total"])


def test_fpm_esta_no_total():
    m = montar(JP)
    assert any(i["valor"] == "47954594.95" for i in m["itens"])


def test_por_tipo_favorecido_em_ordem_alfabetica():
    nomes = [t["tipo_favorecido"] for t in montar(JP)["por_tipo_favorecido"]]
    assert nomes == sorted(nomes)
    assert set(nomes) == {i["tipoFavorecido"] for i in JP}


def test_itens_em_ordem_e_so_com_os_campos_do_contrato():
    itens = montar(JP)["itens"]
    assert len(itens) == 164
    chaves = [(i["tipo"], -Decimal(i["valor"]), i["id"]) for i in itens]
    assert chaves == sorted(chaves)
    for item in itens:
        assert set(item) == CAMPOS_DO_ITEM
        assert set(item["orgao"]) == {"codigo", "nome"}
        assert "grupoDespesa" not in item and "elementoDespesa" not in item


def test_descricao_vira_nome():
    item = next(i for i in montar(JP)["itens"] if i["id"] == JP[0]["id"])
    assert item["orgao"] == {"codigo": JP[0]["orgao"]["codigo"], "nome": JP[0]["orgao"]["descricao"]}
    assert item["modalidade"]["nome"] == JP[0]["modalidadeAplicacaoDespesa"]["descricao"]


def test_os_dois_tipos_sempre_presentes():
    so_tipo_2 = [i for i in JP if i["tipoTransferencia"].startswith("Legais")]
    m = montar(so_tipo_2)
    assert [t["id"] for t in m["por_tipo"]] == [1, 2]
    assert m["por_tipo"][0]["total"] == "0.00" and m["por_tipo"][0]["itens"] == 0


def test_tipo_desconhecido_marcado_e_somado():
    itens = fixture_json("transferencias-tipo-desconhecido.json")
    m = montar(itens)
    novo = m["por_tipo"][-1]
    assert novo["id"] is None and novo["nome"] == "Tipo Novo" and novo["reconhecido"] is False
    assert sum(Decimal(t["total"]) for t in m["por_tipo"]) == Decimal(m["total"])
    assert len(m["por_tipo"]) == 3


def test_valor_negativo_entra_como_publicado():
    m = montar(fixture_json("transferencias-valor-negativo.json"))
    assert m["itens"][0]["valor"] == "-1234.56"
    assert m["total"] == "-1234.56"


def test_negativo_com_espaco_depois_do_sinal():
    itens = fixture_json("transferencias-negativo-com-espaco.json")
    m = montar(itens)
    estorno = next(i for i in m["itens"] if i["id"] == 1154903091)
    assert estorno["valor"] == "-3110.00"
    assert Decimal(m["total"]) == sum(Decimal(i["valor"]) for i in m["itens"])


@pytest.mark.parametrize(
    "tipo_favorecido, codigo",
    [("Pessoa Física", "***.456.789-**"), ("PESSOA FISICA", "x"), ("Outros", "***.456.789-**"), ("Outros", "12345678901")],
)
def test_pessoa_fisica_omitida(tipo_favorecido, codigo):
    item = copy.deepcopy(fixture_json("transferencias-pessoa-fisica.json")[0])
    item["tipoFavorecido"] = tipo_favorecido
    item["favorecido"]["codigo"] = codigo
    m = montar([item])
    assert m["itens"][0]["favorecido"] is None
    texto = repr(m)
    assert "FULANO" not in texto and "456.789" not in texto and "12345678901" not in texto


def test_cnpj_nao_e_pessoa_fisica():
    m = montar(JP[:1])
    assert m["itens"][0]["favorecido"]["codigo"] == JP[0]["favorecido"]["codigo"]


def test_lista_vazia():
    m = montar([], mes="2026-12")
    assert m["publicado"] is False
    assert m["total"] == "0.00"
    assert [(t["id"], t["total"], t["itens"]) for t in m["por_tipo"]] == [(1, "0.00", 0), (2, "0.00", 0)]
    assert m["itens"] == [] and m["por_tipo_favorecido"] == []


def test_premissas_sempre_presentes():
    for itens in (JP, []):
        ids = [p["id"] for p in montar(itens)["premissas"]]
        assert ids == ["cobertura", "lista-vazia", "defasagem", "mes-parcial"]


def test_valor_fora_do_formato():
    with pytest.raises(RespostaInesperada):
        montar_mes_transferencias("2507507", "2024-10", fixture_json("transferencias-valor-invalido.json"), TIPOS)


@pytest.mark.parametrize("campo", ["id", "tipoTransferencia", "valor", "orgao"])
def test_campo_obrigatorio_ausente(campo):
    item = copy.deepcopy(JP[0])
    del item[campo]
    with pytest.raises(RespostaInesperada):
        montar_mes_transferencias("2507507", "2024-10", [item], TIPOS)


def test_premissa_do_mes_parcial():
    premissas = {p["id"]: p["texto"] for p in montar(fixture_json("transferencias-peq-202410.json"))["premissas"]}
    assert "mes-parcial" in premissas
    assert "mês corrente" in premissas["mes-parcial"]
