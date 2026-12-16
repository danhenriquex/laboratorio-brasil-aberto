"""Transformação pandas: das linhas da CVM às tabelas finais (research.md R7–R9; data-model.md; SC-003).

Os valores esperados foram escritos à mão a partir das linhas das fixtures (os números em mil estão nos
comentários), nunca gerados pelo código. Os indicadores conferem com a fórmula aplicada a esses números.
"""

from datetime import date
from decimal import Decimal

import duckdb
import pytest

from tests.conftest import ZIPS_REAIS, construir_base

ROE_MEDIA = 2


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    pasta = tmp_path_factory.mktemp("dados")
    caminho = construir_base(pasta / "base.duckdb", pasta, ZIPS_REAIS)
    with duckdb.connect(str(caminho), read_only=True) as conexao:
        yield conexao


def base_sintetica(tmp_path, nome_zip):
    caminho = construir_base(tmp_path / "base.duckdb", tmp_path, {2024: nome_zip})
    return duckdb.connect(str(caminho), read_only=True)


def linha(conexao, tabela, codigo, ano):
    cursor = conexao.execute(f"select * from {tabela} where codigo_cvm = ? and ano = ?", [codigo, ano])
    nomes = [d[0] for d in cursor.description]
    resultado = cursor.fetchone()
    return None if resultado is None else dict(zip(nomes, resultado, strict=True))


def motivos(conexao, codigo, ano):
    return dict(conexao.execute(
        "select campo, motivo from motivos where codigo_cvm = ? and ano = ?", [codigo, ano]
    ).fetchall())


def reais(mil: int) -> Decimal:
    return Decimal(mil) * 1000


# --- tipos ---


def test_tipos_exatos_das_tabelas(base):
    tipos = dict(base.execute(
        "select column_name, data_type from information_schema.columns where table_name = 'resultados'"
    ).fetchall())
    assert tipos["codigo_cvm"] == "VARCHAR"
    assert tipos["receita_liquida"] == "DECIMAL(38,2)"
    assert tipos["patrimonio_controladores_inicio"] == "DECIMAL(38,2)"
    assert tipos["roe"] == "DOUBLE"
    assert tipos["ano"] == "INTEGER"


# --- Petrobras 2024 (consolidada, MIL) ---


def test_petrobras_2024_valores(base):
    r = linha(base, "resultados", "009512", 2024)
    assert r["receita_liquida"] == reais(490829000)  # DRE 3.01 ÚLTIMO
    assert r["lucro_liquido"] == reais(37009000)  # DRE 3.11
    assert r["lucro_controladores"] == reais(36606000)  # DRE 3.11.01
    assert r["patrimonio_liquido"] == reais(367514000)  # BPP 2.03
    assert r["patrimonio_controladores"] == reais(366006000)  # 367514000 − 1508000 (2.03.09)
    assert r["patrimonio_controladores_inicio"] == reais(380441000)  # PENÚLTIMO: 382340000 − 1899000
    assert r["ativo_total"] == reais(1124797000)  # BPA 1
    assert r["ativo_circulante"] == reais(135212000)  # BPA 1.01
    assert r["passivo_circulante"] == reais(194808000)  # BPP 2.01
    assert r["divida_bruta"] == reais(373467000)  # 68783000 + 304684000
    assert r["caixa"] == reais(46651000)  # 20254000 + 26397000
    assert r["receita_anterior"] == reais(511994000)  # DRE 3.01 PENÚLTIMO
    assert r["lucro_anterior"] == reais(125166000)  # DRE 3.11 PENÚLTIMO


def test_petrobras_2024_indicadores(base):
    r = linha(base, "resultados", "009512", 2024)
    assert r["margem_liquida"] == pytest.approx(37009000 / 490829000, rel=1e-12)
    assert r["roe"] == pytest.approx(36606000 / ((380441000 + 366006000) / ROE_MEDIA), rel=1e-12)
    assert r["divida_liquida_sobre_pl"] == pytest.approx((373467000 - 46651000) / 367514000, rel=1e-12)
    assert r["liquidez_corrente"] == pytest.approx(135212000 / 194808000, rel=1e-12)
    assert r["crescimento_receita"] == pytest.approx(490829000 / 511994000 - 1, rel=1e-12)
    assert r["crescimento_lucro"] == pytest.approx(37009000 / 125166000 - 1, rel=1e-12)
    assert motivos(base, "009512", 2024) == {}


def test_petrobras_2024_documento(base):
    d = linha(base, "documentos", "009512", 2024)
    assert (d["versao"], d["id_documento"], d["data_entrega"]) == (1, "145077", date(2025, 2, 26))
    assert (d["demonstracao"], d["formato"], d["escala_original"]) == ("consolidada", "geral", "MIL")
    assert (d["situacao"], d["motivo"]) == ("entregue", None)
    assert d["data_fim_exercicio"] == date(2024, 12, 31)
    assert d["link_documento"].endswith("NumeroSequencialDocumento=145077")


def test_petrobras_2023_usa_a_versao_mais_recente(base):
    assert linha(base, "documentos", "009512", 2023)["versao"] == 2


# --- WEG e Magazine Luiza 2024 ---


def test_weg_2024(base):
    r = linha(base, "resultados", "005410", 2024)
    assert r["receita_liquida"] == reais(37986941)
    assert r["patrimonio_controladores"] == reais(23125217 - 920996)
    assert r["divida_bruta"] == reais(2850956 + 744281)
    # margem bruta (US5, indicador novo): DRE 3.03 / 3.01 = 12813845 / 37986941 = 0,337322... → 33,73%
    assert r["resultado_bruto"] == reais(12813845)
    assert r["margem_bruta"] == float(reais(12813845)) / float(reais(37986941))
    # giro do ativo (E11, indicador novo): DRE 3.01 / BPA 1 = 37986941 / 41489701 = 0,9155751929858449
    assert r["ativo_total"] == reais(41489701)
    assert r["giro_do_ativo"] == float(reais(37986941)) / float(reais(41489701)) == 0.9155751929858449


def test_magalu_2024_sem_nao_controladores(base):
    r = linha(base, "resultados", "022470", 2024)
    assert r["receita_liquida"] == reais(38038068)
    assert r["patrimonio_liquido"] == r["patrimonio_controladores"] == reais(11319262)  # 2.03.09 = 0
    # lucro de 2023 negativo (−979104): o crescimento do lucro fica vazio
    assert r["crescimento_lucro"] is None
    assert motivos(base, "022470", 2024) == {"crescimento_lucro": "base-negativa-ou-zero"}


# --- formatos ---


def test_banco_do_brasil_formato_financeiro(base):
    d = linha(base, "documentos", "001023", 2024)
    assert d["formato"] == "instituicao_financeira"  # DRE 3.01 "Receitas de Intermediação Financeira"
    r = linha(base, "resultados", "001023", 2024)
    assert r["ativo_total"] == reais(2398719197)
    assert r["lucro_liquido"] == reais(29171564)
    assert r["lucro_controladores"] == reais(26358860)
    nulos = {
        "receita_liquida", "resultado_bruto", "margem_bruta", "patrimonio_liquido", "patrimonio_controladores",
        "ativo_circulante",
        "passivo_circulante", "divida_bruta", "caixa", "receita_anterior", "lucro_anterior",
        "patrimonio_controladores_inicio", "margem_liquida", "roe", "divida_liquida_sobre_pl",
        "liquidez_corrente", "crescimento_receita", "crescimento_lucro", "giro_do_ativo",
    }
    assert {c for c in nulos if r[c] is not None} == set()
    assert motivos(base, "001023", 2024) == dict.fromkeys(nulos, "nao-se-aplica-ao-formato")


def test_porto_seguro_usa_o_plano_geral(base):
    assert linha(base, "documentos", "016659", 2024)["formato"] == "geral"  # BPA 1.01 "Ativo Circulante"
    assert linha(base, "resultados", "016659", 2024)["receita_liquida"] == reais(35243466)


# --- casos das fixtures ---


def test_cpx_linhas_repetidas_contam_uma_vez(base):
    r = linha(base, "resultados", "027839", 2024)
    assert r["receita_liquida"] == reais(2391950)  # cada linha aparece duas vezes, idêntica
    # 3.11.01 publicado como 0: é 0, não ausente
    assert r["lucro_controladores"] == Decimal("0.00")
    assert r["roe"] == 0.0


def test_vivara_escala_unidade(base):
    r = linha(base, "resultados", "024805", 2024)
    assert r["receita_liquida"] == Decimal("2577113417.00")  # UNIDADE: sem multiplicar
    assert linha(base, "documentos", "024805", 2024)["escala_original"] == "UNIDADE"


def test_jalles_machado_exercicio_em_marco(base):
    d = linha(base, "documentos", "025496", 2024)
    assert d["data_fim_exercicio"] == date(2024, 3, 31)
    assert linha(base, "resultados", "025496", 2024)["receita_liquida"] == reais(1909528)


def test_pdg_patrimonio_negativo(base):
    r = linha(base, "resultados", "020478", 2024)
    assert r["patrimonio_liquido"] == reais(-3333497)
    assert r["roe"] is None and r["divida_liquida_sobre_pl"] is None
    m = motivos(base, "020478", 2024)
    assert m["roe"] == "denominador-zero-ou-negativo"
    assert m["divida_liquida_sobre_pl"] == "denominador-zero-ou-negativo"
    # lucro de 2023 positivo (1119394), de 2024 negativo: o crescimento é calculado
    assert r["crescimento_lucro"] == pytest.approx(-429848 / 1119394 - 1, rel=1e-12)


def test_tcp_so_individual(base):
    assert linha(base, "documentos", "024066", 2024)["demonstracao"] == "individual"
    r = linha(base, "resultados", "024066", 2024)
    assert r["lucro_liquido"] == r["lucro_controladores"] == reais(513967)
    assert r["patrimonio_liquido"] == r["patrimonio_controladores"] == reais(839839)
    assert r["patrimonio_controladores_inicio"] == reais(696827)


def test_neoenergia_versao_2(base):
    d = linha(base, "documentos", "015539", 2024)
    assert (d["versao"], d["situacao"]) == (2, "entregue")
    assert linha(base, "resultados", "015539", 2024)["receita_liquida"] == reais(48993000)


def test_even_crescimento_usa_o_comparativo_do_mesmo_documento(base):
    r = linha(base, "resultados", "020524", 2024)
    assert r["receita_anterior"] == reais(1789941)  # PENÚLTIMO do documento de 2024
    assert linha(base, "resultados", "020524", 2023)["receita_liquida"] == reais(2973650)  # ÚLTIMO de 2023
    assert r["crescimento_receita"] == pytest.approx(2157292 / 1789941 - 1, rel=1e-12)


# --- sintéticos ---


def test_conta_repetida_com_valores_diferentes(tmp_path):
    with base_sintetica(tmp_path, "dfp_2024_conta_repetida_valores_diferentes.zip") as b:
        d = linha(b, "documentos", "005410", 2024)
        assert (d["situacao"], d["motivo"]) == ("fora_do_padrao", "conta-repetida-com-valores-diferentes")
        assert linha(b, "resultados", "005410", 2024) is None
        assert linha(b, "resultados", "009512", 2024) is not None


def test_moeda_diferente_do_real(tmp_path):
    with base_sintetica(tmp_path, "dfp_2024_moeda_dolar.zip") as b:
        d = linha(b, "documentos", "024805", 2024)
        assert (d["situacao"], d["motivo"]) == ("fora_do_padrao", "moeda-diferente-do-real")
        assert linha(b, "resultados", "024805", 2024) is None


def test_sem_demonstracoes(tmp_path):
    with base_sintetica(tmp_path, "dfp_2024_sem_demonstracoes.zip") as b:
        d = linha(b, "documentos", "015539", 2024)
        assert (d["situacao"], d["motivo"], d["versao"]) == ("fora_do_padrao", "sem-demonstracoes", 2)
        assert linha(b, "resultados", "015539", 2024) is None


# --- invariantes ---


def test_toda_coluna_nula_tem_um_motivo(base):
    from indicadores_cvm import catalogo

    colunas = [v.id for v in catalogo.VALORES] + [i.id for i in catalogo.INDICADORES]
    for coluna in colunas:
        sem_motivo = base.execute(f"""
            select count(*) from resultados r
            where r.{coluna} is null
              and not exists (select 1 from motivos m
                              where m.codigo_cvm = r.codigo_cvm and m.ano = r.ano and m.campo = '{coluna}')
        """).fetchone()[0]
        motivo_sem_nulo = base.execute(f"""
            select count(*) from motivos m join resultados r using (codigo_cvm, ano)
            where m.campo = '{coluna}' and r.{coluna} is not null
        """).fetchone()[0]
        assert (coluna, sem_motivo, motivo_sem_nulo) == (coluna, 0, 0)
    assert base.execute(
        "select count(*) from (select codigo_cvm, ano, campo from motivos group by all having count(*) > 1)"
    ).fetchone()[0] == 0


def test_nenhum_dado_pessoal_do_cadastro(base):
    colunas = {c for (c,) in base.execute(
        "select column_name from information_schema.columns where table_name = 'empresas'"
    ).fetchall()}
    assert colunas == {
        "codigo_cvm", "cnpj", "nome", "nome_comercial", "situacao", "data_registro", "data_cancelamento",
        "setor", "busca",
    }
    for (tabela,) in base.execute("select table_name from information_schema.tables").fetchall():
        texto = base.execute(f"select string_agg(cast(t as varchar), ' ') from {tabela} t").fetchone()[0] or ""
        for marcador in ("SINTETICO", "exemplo.invalid", "0000-0000"):
            assert marcador not in texto, (tabela, marcador)


def test_empresas_do_cadastro(base):
    cursor = base.execute("select * from empresas where codigo_cvm = '009512'")
    nomes = [d[0] for d in cursor.description]
    linhas = [dict(zip(nomes, r, strict=True)) for r in cursor.fetchall()]
    assert len(linhas) == 1, "a linha repetida do cadastro conta uma vez"
    petrobras = linhas[0]
    assert (petrobras["cnpj"], petrobras["nome"]) == ("33000167000101", "PETRÓLEO BRASILEIRO S.A. - PETROBRAS")
    assert (petrobras["situacao"], petrobras["setor"]) == ("ATIVO", "Petróleo e Gás")
    assert "petroleo brasileiro s.a. petrobras" in petrobras["busca"]  # o nome do índice, sem acentos
    tcp = base.execute("select situacao, data_cancelamento from empresas where codigo_cvm = '024066'").fetchone()
    assert tcp == ("CANCELADA", date(2025, 5, 23))
    assert base.execute("select count(*) from empresas").fetchone()[0] == 12


def test_nomes_anteriores(base):
    nomes = base.execute(
        "select nome, primeiro_ano, ultimo_ano from nomes_anteriores where codigo_cvm = '020524'"
    ).fetchall()
    assert nomes == [("EVEN CONSTRUTORA E INCORPORADORA S.A.", 2023, 2024)]


def test_arquivos_um_por_ano(base):
    linhas = base.execute("select ano, empresas, documentos, etag from arquivos order by ano").fetchall()
    assert [(a, e) for a, e, _, _ in linhas] == [(2023, 11), (2024, 12)]
    assert [d for _, _, d, _ in linhas] == [11, 12]
    assert [e for *_, e in linhas] == ['"fixture-2023"', '"fixture-2024"']


def test_a_transformacao_so_cria_a_tabela_de_verificacoes(base):
    """As verificações rodam depois, como etapa própria da carga (verificacoes.py), igual para as duas formas."""
    assert base.execute("select count(*) from verificacoes").fetchone()[0] == 0
