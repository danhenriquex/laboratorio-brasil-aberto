"""Download e extração dos arquivos da CVM (research.md, R5)."""

import asyncio
import hashlib
import zipfile
from datetime import UTC, datetime

import httpx
import pytest
import respx

from indicadores_cvm.config import Configuracao
from indicadores_cvm.erros import AnoNaoPublicado, FonteIndisponivel, FonteLenta, RespostaInesperada
from indicadores_cvm.fonte_cvm import MEMBROS, FonteCVM
from tests.conftest import CVM, caminho_fixture, ler_fixture

URL_2024 = CVM + "/DOC/DFP/DADOS/dfp_cia_aberta_2024.zip"
URL_CADASTRO = CVM + "/CAD/DADOS/cad_cia_aberta.csv"
CABECALHOS = {"etag": '"abc-123"', "last-modified": "Sun, 13 Dec 2026 10:27:24 GMT"}


def rodar(coro):
    return asyncio.run(coro)


@pytest.fixture
def fonte_http():
    with respx.mock(assert_all_mocked=True, assert_all_called=False) as roteador:
        yield roteador


@pytest.fixture
def fonte(pasta_dados, relogio):
    return FonteCVM(Configuracao(dados=pasta_dados), relogio)


def arquivos_em(pasta):
    return sorted(p.name for p in (pasta / "arquivos").iterdir()) if (pasta / "arquivos").exists() else []


# --- download ---


def test_download_grava_o_zip_e_devolve_a_procedencia(fonte_http, fonte, pasta_dados, relogio):
    conteudo = ler_fixture("dfp_cia_aberta_2024.zip")
    fonte_http.get(URL_2024).respond(200, content=conteudo, headers=CABECALHOS)
    arquivo = rodar(fonte.baixar_ano(2024))
    assert arquivo.ano == 2024
    assert arquivo.url == URL_2024
    assert arquivo.caminho == pasta_dados / "arquivos" / "dfp_cia_aberta_2024.zip"
    assert arquivo.caminho.read_bytes() == conteudo
    assert arquivo.sha256 == hashlib.sha256(conteudo).hexdigest()
    assert arquivo.etag == '"abc-123"'
    assert arquivo.data_arquivo == datetime(2026, 12, 13, 10, 27, 24, tzinfo=UTC)
    assert arquivo.coletado_em == relogio.agora()
    assert arquivos_em(pasta_dados) == ["dfp_cia_aberta_2024.zip"], "o nome temporário não fica"


def test_download_sem_etag_nem_data(fonte_http, fonte):
    fonte_http.get(URL_2024).respond(200, content=ler_fixture("dfp_cia_aberta_2024.zip"))
    arquivo = rodar(fonte.baixar_ano(2024))
    assert (arquivo.etag, arquivo.data_arquivo) == (None, None)


def test_tamanho_diferente_do_content_length(fonte_http, fonte, pasta_dados):
    conteudo = ler_fixture("dfp_cia_aberta_2024.zip")
    fonte_http.get(URL_2024).mock(
        return_value=httpx.Response(200, content=conteudo, headers={"content-length": str(len(conteudo) + 10)})
    )
    with pytest.raises(RespostaInesperada):
        rodar(fonte.baixar_ano(2024))
    assert arquivos_em(pasta_dados) == []


def test_zip_corrompido(fonte_http, fonte, pasta_dados):
    fonte_http.get(URL_2024).respond(200, content=ler_fixture("dfp_2024_corrompido.zip"))
    with pytest.raises(RespostaInesperada):
        rodar(fonte.baixar_ano(2024))
    assert arquivos_em(pasta_dados) == []


def test_zip_sem_o_indice(fonte_http, fonte, pasta_dados, tmp_path):
    caminho = tmp_path / "sem_indice.zip"
    with zipfile.ZipFile(caminho, "w") as z:
        z.writestr("dfp_cia_aberta_DRE_con_2024.csv", "x")
    fonte_http.get(URL_2024).respond(200, content=caminho.read_bytes())
    with pytest.raises(RespostaInesperada, match="dfp_cia_aberta_2024.csv"):
        rodar(fonte.baixar_ano(2024))
    assert arquivos_em(pasta_dados) == []


def test_404_e_ano_nao_publicado_sem_nova_tentativa(fonte_http, fonte, relogio):
    rota = fonte_http.get(URL_2024).respond(404)
    with pytest.raises(AnoNaoPublicado):
        rodar(fonte.baixar_ano(2024))
    assert rota.call_count == 1
    assert relogio.dormidas == []


@pytest.mark.parametrize("falha", [httpx.Response(503), httpx.ConnectError("recusada")])
def test_5xx_e_falha_de_conexao_tentam_tres_vezes(fonte_http, fonte, relogio, falha):
    rota = fonte_http.get(URL_2024)
    if isinstance(falha, httpx.Response):
        rota.mock(return_value=falha)
    else:
        rota.mock(side_effect=falha)
    with pytest.raises(FonteIndisponivel):
        rodar(fonte.baixar_ano(2024))
    assert rota.call_count == 3
    assert relogio.dormidas == [2, 4]


def test_recupera_na_segunda_tentativa(fonte_http, fonte, relogio):
    conteudo = ler_fixture("dfp_cia_aberta_2024.zip")
    fonte_http.get(URL_2024).mock(side_effect=[httpx.Response(502), httpx.Response(200, content=conteudo)])
    assert rodar(fonte.baixar_ano(2024)).sha256 == hashlib.sha256(conteudo).hexdigest()
    assert relogio.dormidas == [2]


def test_prazo_estourado(fonte_http, fonte):
    fonte_http.get(URL_2024).mock(side_effect=httpx.ReadTimeout("lento"))
    with pytest.raises(FonteLenta):
        rodar(fonte.baixar_ano(2024))


# --- download condicional (SC-005) ---


def test_com_arquivo_anterior_o_pedido_e_condicional_e_304_reaproveita(fonte_http, fonte, relogio):
    conteudo = ler_fixture("dfp_cia_aberta_2024.zip")
    rota = fonte_http.get(URL_2024).mock(
        side_effect=[httpx.Response(200, content=conteudo, headers=CABECALHOS), httpx.Response(304)]
    )
    anterior = rodar(fonte.baixar_ano(2024))
    relogio.avancar(60)
    arquivo = rodar(fonte.baixar_ano(2024, anterior))
    pedido = rota.calls.last.request
    assert pedido.headers["if-none-match"] == '"abc-123"'
    assert pedido.headers["if-modified-since"] == "Sun, 13 Dec 2026 10:27:24 GMT"
    assert (arquivo.sha256, arquivo.etag, arquivo.data_arquivo) == (anterior.sha256, anterior.etag, anterior.data_arquivo)
    assert arquivo.caminho.read_bytes() == conteudo
    assert arquivo.coletado_em == relogio.agora(), "a coleta é a confirmação de agora"


def test_condicional_com_versao_nova_baixa_o_corpo(fonte_http, fonte, tmp_path):
    antigo = ler_fixture("dfp_cia_aberta_2024.zip")
    caminho = tmp_path / "outro.zip"
    with zipfile.ZipFile(caminho, "w") as z:
        z.writestr("dfp_cia_aberta_2024.csv", "x")
    novo = caminho.read_bytes()
    fonte_http.get(URL_2024).mock(
        side_effect=[httpx.Response(200, content=antigo, headers=CABECALHOS), httpx.Response(200, content=novo)]
    )
    anterior = rodar(fonte.baixar_ano(2024))
    arquivo = rodar(fonte.baixar_ano(2024, anterior))
    assert arquivo.sha256 == hashlib.sha256(novo).hexdigest()


def test_sem_o_zip_anterior_no_disco_o_pedido_nao_e_condicional(fonte_http, fonte):
    conteudo = ler_fixture("dfp_cia_aberta_2024.zip")
    rota = fonte_http.get(URL_2024).respond(200, content=conteudo, headers=CABECALHOS)
    anterior = rodar(fonte.baixar_ano(2024))
    anterior.caminho.unlink()
    arquivo = rodar(fonte.baixar_ano(2024, anterior))
    assert "if-none-match" not in rota.calls.last.request.headers
    assert arquivo.caminho.read_bytes() == conteudo


def test_304_sem_pedido_condicional_e_resposta_inesperada(fonte_http, fonte):
    fonte_http.get(URL_2024).respond(304)
    with pytest.raises(RespostaInesperada):
        rodar(fonte.baixar_ano(2024))


# --- extração ---


def test_extrai_so_os_sete_membros(fonte, pasta_dados, tmp_path):
    caminho = tmp_path / "dfp_cia_aberta_2024.zip"
    with zipfile.ZipFile(caminho_fixture("dfp_cia_aberta_2024.zip")) as origem, zipfile.ZipFile(caminho, "w") as z:
        for nome in origem.namelist():
            z.writestr(nome, origem.read(nome))
        z.writestr("dfp_cia_aberta_parecer_2024.csv", "SINTETICO;nao deve ser lido")
        z.writestr("dfp_cia_aberta_DVA_con_2024.csv", "x")
    sha = hashlib.sha256(caminho.read_bytes()).hexdigest()
    pasta = fonte.extrair(caminho, 2024, sha)
    assert pasta == pasta_dados / "brutos" / "2024" / sha
    assert sorted(p.name for p in pasta.iterdir()) == sorted(m.format(ano=2024) for m in MEMBROS)
    assert len(MEMBROS) == 7


def test_extracao_repetida_substitui_a_pasta(fonte, pasta_dados):
    caminho = caminho_fixture("dfp_cia_aberta_2024.zip")
    primeira = fonte.extrair(caminho, 2024, "abc")
    (primeira / "lixo.txt").write_text("x")
    segunda = fonte.extrair(caminho, 2024, "abc")
    assert not (segunda / "lixo.txt").exists()


# --- cadastro ---


def test_baixar_cadastro(fonte_http, fonte, pasta_dados):
    conteudo = ler_fixture("cad_cia_aberta.csv")
    fonte_http.get(URL_CADASTRO).respond(200, content=conteudo, headers=CABECALHOS)
    arquivo = rodar(fonte.baixar_cadastro())
    assert arquivo.ano is None
    assert arquivo.caminho == pasta_dados / "arquivos" / "cad_cia_aberta.csv"
    assert arquivo.caminho.read_bytes() == conteudo
    assert arquivo.url == URL_CADASTRO
