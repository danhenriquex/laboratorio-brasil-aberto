"""Carga em segundo plano: estados, inalterada, troca atômica da base e falhas que a preservam (R6, FR-001–FR-005)."""

import asyncio
import threading
import time
from datetime import UTC, datetime

import duckdb
import httpx
import pytest
import respx

from indicadores_cvm import transformacao
from indicadores_cvm.base import GerenciadorBase
from indicadores_cvm.cargas import GerenciadorCargas
from indicadores_cvm.config import Configuracao
from indicadores_cvm.erros import CargaEmAndamento, NaoEncontrado
from indicadores_cvm.servico import Servico
from tests.conftest import ZIPS_REAIS, RelogioFalso, ler_fixture, servir_cvm, zip_modificado
from tests.contrato import schema_do_componente, validar_corpo

WEG_RECEITA_2024 = "005410;DF Consolidado - Demonstração do Resultado;REAL;MIL;ÚLTIMO;2024-01-01;2024-12-31;3.01;"


def rodar(coro):
    return asyncio.run(coro)


@pytest.fixture
def cvm():
    with respx.mock(assert_all_mocked=True, assert_all_called=False) as roteador:
        yield roteador


class Transformacao:
    """A transformação real, contando as chamadas, com pontos para atrasar, falhar ou adulterar a base."""

    def __init__(self):
        self.chamadas = 0
        self.liberar = threading.Event()
        self.liberar.set()
        self.falhar = None
        self.adulterar = None

    def __call__(self, forma, brutos, cadastro, destino):
        self.chamadas += 1
        self.liberar.wait(10)
        if self.falhar is not None:
            raise self.falhar
        resultado = transformacao.transformar(forma, brutos, cadastro, destino)
        if self.adulterar is not None:
            with duckdb.connect(str(destino)) as conexao:
                conexao.execute(self.adulterar)
        return resultado


@pytest.fixture
def ambiente(pasta_dados, relogio):
    config = Configuracao(dados=pasta_dados)
    bases = GerenciadorBase(pasta_dados)
    simulada = Transformacao()
    cargas = GerenciadorCargas(config, relogio, bases, transformar=simulada)
    yield config, bases, cargas, simulada
    bases.fechar()


async def carregar(cargas, anos):
    carga, criada = await cargas.criar(anos)
    assert criada
    return await cargas.aguardar(carga.id)


def receita(bases, codigo, ano):
    with bases.usar() as base:
        return base.resultados(codigo, ano, ano)[ano]["valores"]["receita_liquida"]


def test_carga_completa(cvm, ambiente, relogio):
    _, bases, cargas, simulada = ambiente
    servir_cvm(cvm, ZIPS_REAIS)
    estados = []

    async def roteiro():
        carga, criada = await cargas.criar([2024, 2023])
        assert (criada, carga.estado) == (True, "na_fila")
        while carga.estado not in ("concluida", "falhou", "inalterada"):
            estados.append(carga.estado)
            await asyncio.sleep(0)
        return await cargas.aguardar(carga.id)

    carga = rodar(roteiro())
    assert carga.estado == "concluida", carga.erro
    assert carga.anos == [2023, 2024]
    assert [e for i, e in enumerate(estados) if i == 0 or estados[i - 1] != e][:2] == ["na_fila", "baixando"]
    assert "transformando" in estados and "verificando" in estados
    corpo = carga.para_dict()
    validar_corpo(schema_do_componente("Carga"), corpo)
    assert all(isinstance(corpo["etapas"][e], float) for e in corpo["etapas"])
    assert corpo["por_ano"]["2024"]["resultado"] == "atualizado"
    assert len(corpo["por_ano"]["2024"]["sha256"]) == 64
    assert corpo["por_ano"]["2024"]["data_arquivo"] == "2026-12-13T10:27:24.000Z"
    assert corpo["transformacao"] == "pandas"
    assert {v["teste"] for v in corpo["verificacoes"]} >= {"resultados_unicos", "margem_plausivel"}
    assert corpo["terminada_em"] is not None and corpo["erro"] is None
    assert simulada.chamadas == 1
    with bases.usar() as base:
        assert base.anos_carregados() == [2023, 2024]
        assert base.construcao()["transformacao"] == "pandas"
    assert receita(bases, "009512", 2024) == 490829000000


def test_segunda_carga_igual_e_inalterada(cvm, ambiente):
    _, bases, cargas, simulada = ambiente
    servir_cvm(cvm, ZIPS_REAIS)
    rodar(carregar(cargas, [2023, 2024]))
    inicio = time.monotonic()
    carga = rodar(carregar(cargas, [2023, 2024]))
    assert time.monotonic() - inicio < 10  # SC-005
    assert carga.estado == "inalterada"
    assert {a: p["resultado"] for a, p in carga.para_dict()["por_ano"].items()} == {
        "2023": "inalterado", "2024": "inalterado",
    }
    assert simulada.chamadas == 1, "a segunda carga não transforma"


def test_segunda_carga_usa_pedido_condicional_e_304(cvm, ambiente):
    _, bases, cargas, simulada = ambiente
    rotas = servir_cvm(cvm, ZIPS_REAIS)
    rodar(carregar(cargas, [2023, 2024]))
    for ano in (2023, 2024):
        rotas[ano].mock(return_value=httpx.Response(304))
    carga = rodar(carregar(cargas, [2023, 2024]))
    assert carga.estado == "inalterada"
    assert rotas[2024].calls.last.request.headers["if-none-match"] == '"e-2024"'
    assert {p["resultado"] for p in carga.por_ano.values()} == {"inalterado"}
    assert simulada.chamadas == 1


def test_versao_nova_de_um_ano_troca_a_base(cvm, ambiente, tmp_path):
    _, bases, cargas, _ = ambiente
    servir_cvm(cvm, ZIPS_REAIS)
    rodar(carregar(cargas, [2023, 2024]))
    with bases.usar() as base:
        anterior = base.caminho
    novo = zip_modificado(
        tmp_path / "novo.zip", "dfp_cia_aberta_2024.zip", "dfp_cia_aberta_DRE_con_2024.csv",
        lambda t: t.replace(WEG_RECEITA_2024 + "Receita de Venda de Bens e/ou Serviços;37986941.",
                            WEG_RECEITA_2024 + "Receita de Venda de Bens e/ou Serviços;38000000."),
    )
    servir_cvm(cvm, {2024: novo.read_bytes()})
    carga = rodar(carregar(cargas, [2024]))
    assert carga.estado == "concluida"
    assert carga.para_dict()["por_ano"]["2024"]["resultado"] == "atualizado"
    with bases.usar() as base:
        assert base.caminho != anterior
        assert base.anos_carregados() == [2023, 2024], "a base nova tem os anos já carregados"
    assert receita(bases, "005410", 2024) == 38000000000
    # só a receita da WEG em 2024 e o que deriva dela mudam
    with duckdb.connect(str(anterior), read_only=True) as velha:
        velha.execute(f"attach '{base.caminho}' as nova (read_only)")
        diferentes = velha.execute("""
            select codigo_cvm, ano from (select * from resultados except select * from nova.resultados)
        """).fetchall()
    assert diferentes == [("005410", 2024)]


def test_ano_nao_publicado_e_os_outros_seguem(cvm, ambiente):
    import httpx

    _, bases, cargas, _ = ambiente
    servir_cvm(cvm, {2023: "dfp_cia_aberta_2023.zip", 2024: httpx.Response(404)})
    carga = rodar(carregar(cargas, [2023, 2024]))
    assert carga.estado == "concluida"
    por_ano = carga.para_dict()["por_ano"]
    assert (por_ano["2024"]["resultado"], por_ano["2024"]["sha256"]) == ("nao_publicado", None)
    assert por_ano["2023"]["resultado"] == "atualizado"
    with bases.usar() as base:
        assert base.anos_carregados() == [2023]


# --- falhas que preservam a base ---


def carga_base(cvm, cargas):
    servir_cvm(cvm, ZIPS_REAIS)
    rodar(carregar(cargas, [2023, 2024]))


def apontada(bases):
    with bases.usar() as base:
        return base.caminho


def test_zip_corrompido_preserva_a_base(cvm, ambiente):
    _, bases, cargas, _ = ambiente
    carga_base(cvm, cargas)
    antes = apontada(bases)
    servir_cvm(cvm, {2024: ler_fixture("dfp_2024_corrompido.zip")})
    carga = rodar(carregar(cargas, [2024]))
    assert (carga.estado, carga.erro["tipo"]) == ("falhou", "resposta-inesperada-da-fonte")
    assert apontada(bases) == antes
    assert carga.para_dict()["por_ano"]["2024"]["resultado"] == "falhou"


def test_verificacao_com_erro_preserva_a_base(cvm, ambiente):
    _, bases, cargas, simulada = ambiente
    carga_base(cvm, cargas)
    antes = apontada(bases)
    simulada.adulterar = "delete from motivos"
    servir_cvm(cvm, {2024: ler_fixture("dfp_2024_moeda_dolar.zip")})
    carga = rodar(carregar(cargas, [2024]))
    assert (carga.estado, carga.erro["tipo"]) == ("falhou", "verificacao-falhou")
    assert "motivo_para_cada_nulo" in carga.erro["detalhe"]
    assert apontada(bases) == antes
    assert receita(bases, "024805", 2024) == 2577113417


def test_excecao_na_transformacao_preserva_a_base(cvm, ambiente):
    _, bases, cargas, simulada = ambiente
    carga_base(cvm, cargas)
    antes = apontada(bases)
    simulada.falhar = RuntimeError("quebrou")
    servir_cvm(cvm, {2024: ler_fixture("dfp_2024_moeda_dolar.zip")})
    carga = rodar(carregar(cargas, [2024]))
    assert (carga.estado, carga.erro["tipo"]) == ("falhou", "transformacao-falhou")
    assert apontada(bases) == antes


# --- troca ---


def test_pedido_em_curso_termina_na_base_antiga(cvm, ambiente, tmp_path):
    _, bases, cargas, _ = ambiente
    carga_base(cvm, cargas)
    with bases.usar() as antiga:
        servir_cvm(cvm, {2024: ler_fixture("dfp_2024_moeda_dolar.zip")})
        rodar(carregar(cargas, [2024]))
        assert apontada(bases) != antiga.caminho
        # a base antiga ainda responde: o pedido que a usava termina nela
        assert antiga.resultados("024805", 2024, 2024)[2024]["valores"]["receita_liquida"] == 2577113417
    with pytest.raises(duckdb.ConnectionException):
        antiga.anos_carregados()


def test_ficam_as_duas_ultimas_bases(cvm, ambiente, pasta_dados):
    _, bases, cargas, _ = ambiente
    carga_base(cvm, cargas)
    for nome in ("dfp_2024_moeda_dolar.zip", "dfp_2024_sem_demonstracoes.zip", "dfp_cia_aberta_2024.zip"):
        servir_cvm(cvm, {2024: ler_fixture(nome)})
        assert rodar(carregar(cargas, [2024])).estado == "concluida"
    arquivos = sorted((pasta_dados / "base").glob("base-*.duckdb"))
    assert len(arquivos) == 2
    assert apontada(bases) in arquivos


# --- uma por vez ---


def test_uma_carga_por_vez(cvm, ambiente):
    _, _, cargas, simulada = ambiente
    servir_cvm(cvm, ZIPS_REAIS)
    simulada.liberar.clear()

    async def roteiro():
        primeira, criada = await cargas.criar([2023, 2024])
        mesma, criada_de_novo = await cargas.criar([2024, 2023])
        assert (criada, criada_de_novo, mesma.id) == (True, False, primeira.id)
        with pytest.raises(CargaEmAndamento) as erro:
            await cargas.criar([2024])
        assert erro.value.id_carga == primeira.id
        assert cargas.em_curso() is primeira
        simulada.liberar.set()
        await cargas.aguardar(primeira.id)
        assert cargas.em_curso() is None
        assert cargas.ultima() is primeira

    rodar(roteiro())


def test_carga_desconhecida(ambiente):
    _, _, cargas, _ = ambiente
    with pytest.raises(NaoEncontrado):
        cargas.obter("00000000-0000-0000-0000-000000000000")


# --- estado da base ---


def test_estado_da_base_marca_o_ano_incompleto(cvm, pasta_dados):
    relogio = RelogioFalso(datetime(2025, 3, 1, 15, 0, tzinfo=UTC))
    config = Configuracao(dados=pasta_dados)
    bases = GerenciadorBase(pasta_dados)
    cargas = GerenciadorCargas(config, relogio, bases)
    servir_cvm(cvm, ZIPS_REAIS)
    rodar(carregar(cargas, [2023, 2024]))
    estado = Servico(bases, config, relogio, cargas).estado_base()["dados"]
    validar_corpo(schema_do_componente("EstadoBase"), estado)
    assert {a["ano"]: a["possivelmente_incompleto"] for a in estado["anos"]} == {2023: False, 2024: True}
    assert (estado["transformacao"], estado["carga_em_curso"]) == ("pandas", None)
    assert estado["ultima_carga"]["estado"] == "concluida"
    bases.fechar()


def test_estado_da_base_vazia(pasta_dados, relogio):
    config = Configuracao(dados=pasta_dados)
    bases = GerenciadorBase(pasta_dados)
    estado = Servico(bases, config, relogio, GerenciadorCargas(config, relogio, bases)).estado_base()["dados"]
    validar_corpo(schema_do_componente("EstadoBase"), estado)
    assert estado == {"anos": [], "transformacao": None, "carregada_em": None, "verificacoes": [],
                      "carga_em_curso": None, "ultima_carga": None}


def test_resumo_interno_sem_linhas_cruas_do_csv():
    """O detalhe que vai para o registro tira as linhas com `;` (linhas cruas dos CSVs, que podem ser do cadastro)."""
    from indicadores_cvm.cargas import resumo_interno

    erro = RuntimeError(
        "Conversion Error: CSV Error on Line: 3\n"
        "Original Line: 11.111.111/0001-11;EMPRESA;RESPONSAVEL-SINTETICO;responsavel@exemplo.invalid\n"
        "  Possible fixes: ..."
    )
    resumo = resumo_interno(erro)
    assert resumo.startswith("RuntimeError: Conversion Error")
    assert "RESPONSAVEL" not in resumo and "exemplo.invalid" not in resumo
    assert len(resumo_interno(RuntimeError("x" * 5000))) <= 2000
