"""Paridade: as formas `pandas` e `dbt` produzem a mesma base, bit a bit (SC-004; research.md R2, R9).

Cada forma constrói a base das fixtures e roda as suas verificações; depois, cada tabela final é comparada linha a
linha, ordenada pela chave: os `DOUBLE` pelos 8 bytes (`struct.pack("<d", x)`), os `DECIMAL` como `Decimal`, os nulos
como nulos. Uma diferença mostra a tabela, a chave, a coluna e os dois valores.
"""

from __future__ import annotations

import struct
from decimal import Decimal
from pathlib import Path

import duckdb
import pytest

from indicadores_cvm.transformacao import construir
from indicadores_cvm.transformacao.verificacoes import verificar
from tests.conftest import ZIPS_REAIS, arquivo_fixture, caminho_fixture, extrair_fixture, zip_modificado

pytestmark = pytest.mark.dbt

CHAVES = {
    "empresas": ["codigo_cvm"],
    "nomes_anteriores": ["codigo_cvm", "nome"],
    "documentos": ["codigo_cvm", "ano"],
    "resultados": ["codigo_cvm", "ano"],
    "motivos": ["codigo_cvm", "ano", "campo"],
    "premissas_aplicadas": ["codigo_cvm", "ano", "campo", "premissa"],
    "arquivos": ["ano"],
    "verificacoes": ["teste"],
}
FORMAS = ("pandas", "dbt")


def construir_com(forma: str, pasta: Path, zips: dict[int, str]) -> Path:
    """A base de uma forma, como a carga a deixa antes da troca: tabelas finais, `arquivos` e `verificacoes`."""
    pasta.mkdir(parents=True, exist_ok=True)
    brutos = {ano: extrair_fixture(nome, ano, pasta) for ano, nome in zips.items()}
    arquivos = {ano: arquivo_fixture(ano, nome) for ano, nome in zips.items()}
    destino = pasta / f"base-{forma}.duckdb"
    construir(forma, brutos, caminho_fixture("cad_cia_aberta.csv"), arquivos, destino)
    verificar(destino, forma)
    return destino


def _comparavel(valor):
    if isinstance(valor, float):
        return ("double", struct.pack("<d", valor))
    if isinstance(valor, Decimal):
        return ("decimal", valor)
    return (type(valor).__name__, valor)


def colunas(conexao, tabela: str) -> list[tuple[str, str]]:
    return conexao.execute(
        "select column_name, data_type from information_schema.columns "
        "where table_schema = 'main' and table_name = ? order by ordinal_position", [tabela]
    ).fetchall()


def linhas(conexao, tabela: str) -> dict[tuple, dict]:
    ordem = ", ".join(CHAVES[tabela])
    cursor = conexao.execute(f"select * from {tabela} order by {ordem}")
    nomes = [d[0] for d in cursor.description]
    resultado = {}
    for linha in cursor.fetchall():
        registro = dict(zip(nomes, linha, strict=True))
        chave = tuple(registro[c] for c in CHAVES[tabela])
        assert chave not in resultado, f"{tabela}: chave repetida {chave}"
        resultado[chave] = registro
    return resultado


def diferencas(base_a: Path, base_b: Path) -> list[str]:
    """Todas as diferenças entre as duas bases, uma por linha de texto."""
    achadas: list[str] = []
    with duckdb.connect(str(base_a), read_only=True) as a, duckdb.connect(str(base_b), read_only=True) as b:
        tabelas_a = {t for (t,) in a.execute("select table_name from information_schema.tables where table_schema = 'main'").fetchall()}
        tabelas_b = {t for (t,) in b.execute("select table_name from information_schema.tables where table_schema = 'main'").fetchall()}
        if tabelas_a != tabelas_b:
            achadas.append(f"tabelas: {sorted(tabelas_a)} != {sorted(tabelas_b)}")
        for tabela in CHAVES:
            if colunas(a, tabela) != colunas(b, tabela):
                achadas.append(f"{tabela}: colunas {colunas(a, tabela)} != {colunas(b, tabela)}")
                continue
            linhas_a, linhas_b = linhas(a, tabela), linhas(b, tabela)
            for chave in sorted(linhas_a.keys() - linhas_b.keys(), key=str):
                achadas.append(f"{tabela} {chave}: só na primeira")
            for chave in sorted(linhas_b.keys() - linhas_a.keys(), key=str):
                achadas.append(f"{tabela} {chave}: só na segunda")
            for chave in sorted(linhas_a.keys() & linhas_b.keys(), key=str):
                for coluna, valor_a in linhas_a[chave].items():
                    valor_b = linhas_b[chave][coluna]
                    if _comparavel(valor_a) != _comparavel(valor_b):
                        achadas.append(f"{tabela} {chave} {coluna}: {valor_a!r} != {valor_b!r}")
    return achadas


@pytest.fixture(scope="module")
def bases(tmp_path_factory):
    pasta = tmp_path_factory.mktemp("paridade")
    return {forma: construir_com(forma, pasta / forma, ZIPS_REAIS) for forma in FORMAS}


def test_as_duas_formas_produzem_a_mesma_base(bases):
    achadas = diferencas(bases["pandas"], bases["dbt"])
    assert not achadas, "\n".join(achadas[:50])


def test_a_comparacao_cobre_todas_as_linhas(bases):
    with duckdb.connect(str(bases["dbt"]), read_only=True) as conexao:
        contagem = {t: conexao.execute(f"select count(*) from {t}").fetchone()[0] for t in CHAVES}
    assert contagem["empresas"] == 12
    assert contagem["documentos"] == 23
    assert contagem["resultados"] > 0 and contagem["motivos"] > 0
    assert contagem["premissas_aplicadas"] == 0  # nenhuma soma parcial nos recortes reais: ver o teste seguinte
    assert contagem["verificacoes"] == 8


def test_a_comparacao_acha_uma_diferenca(bases, tmp_path):
    """O comparador não é cego: um bit a menos num indicador e um valor trocado aparecem na mensagem."""
    copia = tmp_path / "alterada.duckdb"
    copia.write_bytes(bases["dbt"].read_bytes())
    with duckdb.connect(str(copia)) as conexao:
        conexao.execute("update resultados set roe = nextafter(roe, 0) where codigo_cvm = '009512' and ano = 2024")
        conexao.execute("update empresas set setor = 'outro' where codigo_cvm = '005410'")
    achadas = diferencas(bases["pandas"], copia)
    assert len(achadas) == 2
    assert any(a.startswith("resultados ('009512', 2024) roe:") for a in achadas)
    assert any(a.startswith("empresas ('005410',) setor:") for a in achadas)


def test_soma_parcial(tmp_path, monkeypatch):
    """Sem a linha 1.01.02 (aplicações financeiras) da WEG em 2024, o caixa é soma parcial nas duas formas."""
    import tests.conftest as base_dos_testes

    def sem_aplicacoes(texto: str) -> str:
        return "".join(
            linha for linha in texto.splitlines(keepends=True)
            if not (";005410;" in linha and ";ÚLTIMO;" in linha and ";1.01.02;" in linha)
        )

    alterado = zip_modificado(tmp_path / "dfp_2024_soma_parcial.zip", "dfp_cia_aberta_2024.zip",
                              "dfp_cia_aberta_BPA_con_2024.csv", sem_aplicacoes)
    original = base_dos_testes.caminho_fixture
    monkeypatch.setattr(base_dos_testes, "caminho_fixture",
                        lambda nome: alterado if nome == alterado.name else original(nome))
    construidas = {forma: construir_com(forma, tmp_path / forma, {2024: alterado.name}) for forma in FORMAS}
    achadas = diferencas(construidas["pandas"], construidas["dbt"])
    assert not achadas, "\n".join(achadas[:50])
    with duckdb.connect(str(construidas["dbt"]), read_only=True) as conexao:
        assert conexao.execute("select codigo_cvm, ano, campo, premissa from premissas_aplicadas").fetchall() == [
            ("005410", 2024, "caixa", "soma-parcial")
        ]


@pytest.mark.parametrize("nome_zip", [
    "dfp_2024_conta_repetida_valores_diferentes.zip",
    "dfp_2024_moeda_dolar.zip",
    "dfp_2024_sem_demonstracoes.zip",
])
def test_sinteticos(tmp_path, nome_zip):
    construidas = {forma: construir_com(forma, tmp_path / forma, {2024: nome_zip}) for forma in FORMAS}
    achadas = diferencas(construidas["pandas"], construidas["dbt"])
    assert not achadas, "\n".join(achadas[:50])
