"""Transformação polars: o que é próprio da terceira forma (E11, research.md R3–R5, R9).

A igualdade com as outras formas, tabela a tabela, está em `tests/paridade`. Aqui ficam o arredondamento dos empates,
a leitura latin-1 com aspas soltas, as colunas permitidas do cadastro, a ordem das linhas e alguns valores à mão.
"""

import random
import zipfile
from decimal import Decimal

import duckdb
import polars as pl
import pytest

from indicadores_cvm.transformacao import polars_
from indicadores_cvm.transformacao.comparar import diferencas
from tests.conftest import ZIPS_REAIS, caminho_fixture, construir_base


def reais(mil: int) -> Decimal:
    return Decimal(mil) * 1000


# --- arredondamento (R4) ---


@pytest.mark.parametrize(("texto", "esperado"), [
    ("0.1250000000", "0.13"),
    ("-0.1250000000", "-0.13"),
    ("0.1350000000", "0.14"),
    ("0.0050000000", "0.01"),
    ("1.0049999999", "1.00"),
    ("2.5550000001", "2.56"),
    ("-2.5550000001", "-2.56"),
    ("37986941000.0000000000", "37986941000.00"),
    ("0", "0.00"),
])
def test_arredonda_meio_para_cima_para_longe_do_zero(texto, esperado):
    serie = pl.DataFrame({"x": [texto]}).select(polars_.em_centavos(pl.col("x").str.to_decimal(scale=10)))
    assert serie.dtypes[0] == pl.Decimal(38, 2)
    assert serie.item() == Decimal(esperado)


def test_a_escala_multiplica_antes_de_arredondar():
    """0,0005 mil = 0,50 real; 0,00012345 mil = 0,12345 → 0,12."""
    quadro = pl.DataFrame({"x": ["0.0005000000", "0.0001234500"]})
    valor = polars_.em_centavos(pl.col("x").str.to_decimal(scale=10) * pl.lit(1000).cast(pl.Decimal(38, 0)))
    assert quadro.select(valor).to_series().to_list() == [Decimal("0.50"), Decimal("0.12")]


# --- leitura (R3) ---


def test_le_latin1_com_aspas_soltas(tmp_path):
    caminho = tmp_path / "linhas.csv"
    caminho.write_bytes(
        'CD_CONTA;DS_CONTA;VL_CONTA\n'
        '2.03;"Senior Notes" Reestruturados;10.0000000000\n'
        '2.03.09;Participação dos Não Controladores;"1"\n'.encode("latin-1")
    )
    quadro = polars_.ler(caminho)
    assert quadro["DS_CONTA"].to_list() == ['"Senior Notes" Reestruturados', "Participação dos Não Controladores"]
    assert quadro["VL_CONTA"].to_list() == ["10.0000000000", '"1"']
    assert set(quadro.dtypes) == {pl.String}


def test_o_cadastro_lido_so_tem_as_colunas_permitidas(tmp_path):
    caminho = tmp_path / "cad_cia_aberta.csv"
    colunas = [*polars_.COLUNAS_CADASTRO, "RESP", "TP_RESP", "EMAIL_RESP", "TEL_RESP", "LOGRADOURO", "EMAIL"]
    linha = ["00.000.000/0001-00", "EMPRESA SINTÉTICA S.A.", "", "999999", "ATIVO", "2020-01-01", "", "Outro",
             "Categoria A", "Pessoa Fictícia", "DIRETOR", "ficticio@example.invalid", "0000-0000", "Rua X", "x@y.invalid"]
    caminho.write_bytes((";".join(colunas) + "\n" + ";".join(linha) + "\n").encode("latin-1"))
    quadro = polars_.ler_cadastro(caminho)
    assert quadro.columns == polars_.COLUNAS_CADASTRO


# --- determinismo (R5) ---


def _embaralhar_zip(origem, destino, semente):
    sorteio = random.Random(semente)
    with zipfile.ZipFile(origem) as entrada, zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as saida:
        for nome in entrada.namelist():
            cabecalho, *linhas = entrada.read(nome).decode("latin-1").splitlines(keepends=True)
            sorteio.shuffle(linhas)
            saida.writestr(nome, (cabecalho + "".join(linhas)).encode("latin-1"))
    return destino


def test_embaralhar_as_linhas_nao_muda_a_base(tmp_path, monkeypatch):
    import tests.conftest as base_dos_testes

    embaralhados = {
        ano: _embaralhar_zip(caminho_fixture(nome), tmp_path / f"embaralhado_{nome}", 11 + ano)
        for ano, nome in ZIPS_REAIS.items()
    }
    original = base_dos_testes.caminho_fixture
    nomes = {p.name: p for p in embaralhados.values()}
    monkeypatch.setattr(base_dos_testes, "caminho_fixture", lambda nome: nomes.get(nome) or original(nome))

    referencia = construir_base(tmp_path / "ref" / "base.duckdb", tmp_path / "ref", ZIPS_REAIS, "polars")
    embaralhada = construir_base(
        tmp_path / "emb" / "base.duckdb", tmp_path / "emb", {a: p.name for a, p in embaralhados.items()}, "polars"
    )
    achadas = [a for a in diferencas(referencia, embaralhada) if not a.startswith("arquivos ")]
    assert not achadas, "\n".join(achadas[:50])


# --- valores à mão (os mesmos da forma pandas) ---


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    pasta = tmp_path_factory.mktemp("dados-polars")
    caminho = construir_base(pasta / "base.duckdb", pasta, ZIPS_REAIS, "polars")
    with duckdb.connect(str(caminho), read_only=True) as conexao:
        yield conexao


def _linha(conexao, tabela, codigo, ano):
    cursor = conexao.execute(f"select * from {tabela} where codigo_cvm = ? and ano = ?", [codigo, ano])
    nomes = [d[0] for d in cursor.description]
    return dict(zip(nomes, cursor.fetchone(), strict=True))


def test_weg_2024(base):
    r = _linha(base, "resultados", "005410", 2024)
    assert r["receita_liquida"] == reais(37986941) == Decimal("37986941000.00")
    assert r["resultado_bruto"] == reais(12813845)
    assert round(r["margem_bruta"] * 100, 2) == 33.73
    assert r["margem_bruta"] == float(reais(12813845)) / float(reais(37986941))
    assert r["ativo_total"] == reais(41489701)
    assert r["giro_do_ativo"] == float(reais(37986941)) / float(reais(41489701)) == 0.9155751929858449


def test_banco_do_brasil_nao_se_aplica_ao_formato(base):
    assert _linha(base, "documentos", "001023", 2024)["formato"] == "instituicao_financeira"
    r = _linha(base, "resultados", "001023", 2024)
    assert r["receita_liquida"] is None
    assert r["lucro_liquido"] == reais(29171564)
    motivos = dict(base.execute(
        "select campo, motivo from motivos where codigo_cvm = '001023' and ano = 2024"
    ).fetchall())
    assert motivos["receita_liquida"] == motivos["roe"] == motivos["giro_do_ativo"] == "nao-se-aplica-ao-formato"
    assert "lucro_liquido" not in motivos


def test_a_transformacao_so_cria_a_tabela_de_verificacoes(base):
    """Como na forma pandas, as verificações rodam depois, como etapa da carga, e não duas vezes."""
    assert base.execute("select count(*) from verificacoes").fetchone()[0] == 0


# --- número ilegível (convergência, T022) ---


@pytest.mark.parametrize("forma", ["pandas", "polars"])
@pytest.mark.parametrize("trocado", ["trinta e sete", ""])
def test_numero_ilegivel_derruba_a_transformacao(tmp_path, monkeypatch, forma, trocado):
    """Um VL_CONTA usado que não é número para a transformação nas duas formas, em vez de virar `conta-ausente`."""
    import tests.conftest as base_dos_testes
    from tests.conftest import zip_modificado

    def ilegivel(texto: str) -> str:
        assert texto.count(";37986941.0000000000;") == 1  # DRE 3.01 da WEG, ÚLTIMO
        return texto.replace(";37986941.0000000000;", f";{trocado};")

    alterado = zip_modificado(tmp_path / "dfp_2024_ilegivel.zip", "dfp_cia_aberta_2024.zip",
                              "dfp_cia_aberta_DRE_con_2024.csv", ilegivel)
    original = base_dos_testes.caminho_fixture
    monkeypatch.setattr(base_dos_testes, "caminho_fixture",
                        lambda nome: alterado if nome == alterado.name else original(nome))
    with pytest.raises(Exception):  # noqa: B017 (cada forma levanta a sua exceção; a carga trata todas iguais)
        construir_base(tmp_path / "base.duckdb", tmp_path, {2024: alterado.name}, forma)
