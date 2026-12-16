"""US6: cada falha tem o erro ou o aviso certo, sem número adivinhado, com as três formas de transformar.

- documentos fora do padrão (os três sintéticos) e a escala MIL sem perda;
- carga com a CVM fora ou lenta: `falhou` com o tipo certo, e a base anterior continua;
- E2 lento: os indicadores chegam dentro do prazo do E2, com a comparação ausente e o motivo;
- nenhuma mensagem expõe caminho de arquivo, SQL ou corpo bruto (FR-026).
"""

from __future__ import annotations

import asyncio
import re
import time
import zipfile
from pathlib import Path

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

import tests.conftest as base_dos_testes
from indicadores_cvm.api import criar_app
from indicadores_cvm.base import publicar
from indicadores_cvm.config import Configuracao
from indicadores_cvm.transformacao.verificacoes import verificar
from tests.contrato import validar_resposta
from tests.e2_simulado import servir_e2
from tests.conftest import E2
from tests.integration.conftest import assert_problema
from tests.integration.test_api_cargas import aguardar

ROTA = "/v1/empresas/{codigo_cvm}/indicadores"


@pytest.fixture(params=["pandas", pytest.param("dbt", marks=pytest.mark.dbt), "polars"])
def forma(request):
    return request.param


@pytest.fixture
def zips_extras(monkeypatch):
    """Zips montados no teste, servidos pelos mesmos auxiliares das fixtures (pelo nome do arquivo)."""
    extras: dict[str, Path] = {}
    original = base_dos_testes.caminho_fixture
    monkeypatch.setattr(base_dos_testes, "caminho_fixture", lambda nome: extras.get(nome) or original(nome))
    return extras


def pedidor(cliente):
    def pedir(metodo, caminho, modelo=None, **kwargs):
        r = cliente.request(metodo, caminho, **kwargs)
        validar_resposta(metodo, modelo or caminho, r)
        return r

    return pedir


def cliente_com(pasta: Path, forma: str, zips: dict[int, str], relogio, **config):
    """Um serviço com a base construída por `forma` a partir de `zips` (nomes das fixtures ou de `zips_extras`)."""
    destino = base_dos_testes.construir_base(pasta / "base" / "base-teste.duckdb", pasta, zips, forma)
    verificar(destino, forma)
    publicar(pasta, destino)
    return TestClient(criar_app(Configuracao(dados=pasta, transformacao=forma, **config), relogio=relogio))


def ano_2024(pedir, codigo):
    r = pedir("GET", f"/v1/empresas/{codigo}/indicadores?inicio=2024&fim=2024", ROTA)
    assert r.status_code == 200
    return r.json()["dados"]["anos"][0]


# --- documentos fora do padrão e escala ---


@pytest.mark.parametrize(("nome_zip", "codigo", "motivo"), [
    ("dfp_2024_conta_repetida_valores_diferentes.zip", "5410", "conta-repetida-com-valores-diferentes"),
    ("dfp_2024_moeda_dolar.zip", "24805", "moeda-diferente-do-real"),
    ("dfp_2024_sem_demonstracoes.zip", "15539", "sem-demonstracoes"),
])
def test_sinteticos_fora_do_padrao(tmp_path, relogio, forma, nome_zip, codigo, motivo):
    with cliente_com(tmp_path, forma, {2024: nome_zip}, relogio) as cliente:
        ano = ano_2024(pedidor(cliente), codigo)
    assert ano["situacao"] == "fora_do_padrao"
    assert ano["motivo"] == motivo
    assert ano["valores"] == {} and ano["indicadores"] == {}
    # sem demonstrações, não há formato nem escala: o contrato pede o documento inteiro ou nada
    assert (ano["documento"] is None) == (motivo == "sem-demonstracoes")


def test_escala_mil_sem_perda(tmp_path, relogio, forma, zips_extras):
    """Um valor em mil com casas decimais: 123,456 mil vira exatamente 123.456,00 reais."""

    def com_casas(texto: str) -> str:
        return texto.replace(
            ";ÚLTIMO;2024-12-31;1.01.02;Aplicações Financeiras;648477.0000000000;",
            ";ÚLTIMO;2024-12-31;1.01.02;Aplicações Financeiras;123.4560000000;",
        )

    nome = "dfp_2024_com_casas.zip"
    zips_extras[nome] = base_dos_testes.zip_modificado(
        tmp_path / nome, "dfp_cia_aberta_2024.zip", "dfp_cia_aberta_BPA_con_2024.csv", com_casas
    )
    with zipfile.ZipFile(zips_extras[nome]) as z:
        assert ";123.4560000000;" in z.read("dfp_cia_aberta_BPA_con_2024.csv").decode("latin-1")
    with cliente_com(tmp_path / "dados", forma, {2024: nome}, relogio) as cliente:
        ano = ano_2024(pedidor(cliente), "5410")
    # caixa = 1.01.01 + 1.01.02 = 7.347.599 mil + 123,456 mil = 7.347.722.456,00 reais
    assert ano["valores"]["caixa"]["valor"] == "7347722456.00"


# --- cargas com a CVM falhando ---


@pytest.fixture
def cvm():
    with respx.mock(assert_all_mocked=False, assert_all_called=False) as roteador:
        roteador.route(host="testserver").pass_through()
        yield roteador


def servico_de_cargas(pasta_dados, relogio, forma, **config):
    return TestClient(criar_app(Configuracao(dados=pasta_dados, transformacao=forma, **config), relogio=relogio))


def test_cvm_fora_falha_e_a_base_anterior_continua(cvm, pasta_dados, relogio, forma):
    rotas = base_dos_testes.servir_cvm(cvm, {2024: "dfp_cia_aberta_2024.zip"})
    with servico_de_cargas(pasta_dados, relogio, forma) as cliente:
        pedir = pedidor(cliente)
        primeira = pedir("POST", "/v1/cargas", json={"anos": [2024]})
        assert aguardar(pedir, primeira.headers["Location"])["estado"] == "concluida"

        rotas[2024].side_effect = httpx.ConnectError("conexão recusada")
        segunda = pedir("POST", "/v1/cargas", json={"anos": [2024]})
        carga = aguardar(pedir, segunda.headers["Location"])
        assert carga["estado"] == "falhou"
        assert carga["erro"]["tipo"] == "fonte-indisponivel"
        assert rotas[2024].call_count == 1 + 3  # a carga boa e as três tentativas
        sem_detalhes_internos(carga["erro"]["detalhe"], pasta_dados)

        # as consultas seguem na base anterior
        assert ano_2024(pedir, "5410")["situacao"] == "entregue"
        assert pedir("GET", "/v1/base").json()["dados"]["ultima_carga"]["estado"] == "falhou"


def test_cvm_lenta_falha_com_fonte_lenta(cvm, pasta_dados, relogio, forma):
    async def lenta(request):
        await asyncio.sleep(2)
        return httpx.Response(200, content=b"")

    rotas = base_dos_testes.servir_cvm(cvm, {})
    rotas[2024] = cvm.get(f"{base_dos_testes.CVM}/DOC/DFP/DADOS/dfp_cia_aberta_2024.zip").mock(side_effect=lenta)
    with servico_de_cargas(pasta_dados, relogio, forma, prazo_download_s=0.2) as cliente:
        pedir = pedidor(cliente)
        inicio = time.monotonic()
        carga = aguardar(pedir, pedir("POST", "/v1/cargas", json={"anos": [2024]}).headers["Location"])
        decorrido = time.monotonic() - inicio
    assert carga["estado"] == "falhou"
    assert carga["erro"]["tipo"] == "fonte-lenta"
    assert decorrido < 1.5
    sem_detalhes_internos(carga["erro"]["detalhe"], pasta_dados)


# --- E2 lento ---


def test_e2_lento_nao_atrasa_os_indicadores(tmp_path, relogio, forma):
    prazo = 0.3

    async def lento(request):
        await asyncio.sleep(3)
        return httpx.Response(200, json={})

    with respx.mock(assert_all_mocked=False, assert_all_called=False) as roteador:
        roteador.route(host="testserver").pass_through()
        roteador.route(url__startswith=E2).mock(side_effect=lento)
        with cliente_com(tmp_path, forma, base_dos_testes.ZIPS_REAIS, relogio, url_e2=E2, prazo_e2_s=prazo) as cliente:
            pedir = pedidor(cliente)
            inicio = time.monotonic()
            r = pedir("GET", "/v1/empresas/22470/indicadores?inicio=2023&fim=2024&comparar=true", ROTA)
            decorrido = time.monotonic() - inicio
    assert r.status_code == 200
    assert decorrido < prazo + 0.7  # o prazo do E2 mais uma margem
    for ano in r.json()["dados"]["anos"]:
        assert ano["situacao"] == "entregue" and ano["indicadores"]["margem_liquida"]["valor"] is not None
        assert ano["comparacao"] is None
        assert ano["motivo_comparacao"] == "e2-indisponivel"


def test_e2_lento_tambem_com_uma_serie_so(tmp_path, relogio, forma):
    """A Selic responde; o IPCA demora: a comparação também fica ausente, no prazo."""
    async def lento(request):
        await asyncio.sleep(3)
        return httpx.Response(200, json={})

    with respx.mock(assert_all_mocked=False, assert_all_called=False) as roteador:
        roteador.route(host="testserver").pass_through()
        rotas = servir_e2(roteador, 2023, 2024)
        rotas["13522"].side_effect = lento
        with cliente_com(tmp_path, forma, base_dos_testes.ZIPS_REAIS, relogio, url_e2=E2, prazo_e2_s=0.3) as cliente:
            inicio = time.monotonic()
            r = pedidor(cliente)("GET", "/v1/empresas/22470/indicadores?inicio=2023&fim=2024&comparar=true", ROTA)
            decorrido = time.monotonic() - inicio
    assert decorrido < 1.0
    assert {a["motivo_comparacao"] for a in r.json()["dados"]["anos"]} == {"e2-indisponivel"}


# --- mensagens sem detalhes internos (FR-026) ---

_SQL = re.compile(r"\b(select|from|where|insert|create table|read_csv|cast\()\b", re.IGNORECASE)


def sem_detalhes_internos(texto: str, pasta: Path) -> None:
    assert str(pasta) not in texto
    assert not re.search(r"(/private|/tmp|/var/folders|/Users|/home)/", texto), texto
    assert "transformacao_dbt" not in texto and ".csv" not in texto and ".sql" not in texto, texto
    assert not _SQL.search(texto), texto
    assert "Traceback" not in texto and "CD_CVM" not in texto, texto


def test_transformacao_que_falha_nao_expoe_detalhes(cvm, pasta_dados, relogio, forma, tmp_path):
    """Um número ilegível na DRE derruba a transformação em todas as formas; a carga diz o quê, sem SQL nem caminhos."""

    def ilegivel(texto: str) -> str:
        return texto.replace(";37986941.0000000000;", ";trinta e sete;", 1)

    quebrado = base_dos_testes.zip_modificado(
        tmp_path / "quebrado.zip", "dfp_cia_aberta_2024.zip", "dfp_cia_aberta_DRE_con_2024.csv", ilegivel
    )
    assert quebrado.read_bytes() != base_dos_testes.ler_fixture("dfp_cia_aberta_2024.zip")
    base_dos_testes.servir_cvm(cvm, {2024: quebrado.read_bytes()})
    with servico_de_cargas(pasta_dados, relogio, forma) as cliente:
        pedir = pedidor(cliente)
        carga = aguardar(pedir, pedir("POST", "/v1/cargas", json={"anos": [2024]}).headers["Location"], limite_s=60)
        assert carga["estado"] == "falhou"
        assert carga["erro"]["tipo"] == "transformacao-falhou"
        sem_detalhes_internos(carga["erro"]["detalhe"], pasta_dados)
        assert "2024" in carga["erro"]["detalhe"]  # diz quais anos a carga tentava montar
        # nada ficou para trás nem foi trocado
        assert pedir("GET", "/v1/base").json()["dados"]["anos"] == []
        assert_problema(pedir("GET", "/v1/empresas/5410/indicadores", ROTA), 404, "ano-nao-carregado")
    assert not list((pasta_dados / "base").glob("base-*"))
