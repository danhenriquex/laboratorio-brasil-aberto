"""US4: encontrar a empresa por parte do nome (atual ou anterior) ou pelo CNPJ, sobre a base das fixtures."""

import pytest

from tests.integration.conftest import assert_problema

BUSCA = "/v1/empresas"
EMPRESA = "/v1/empresas/{codigo_cvm}"


def buscar(pedir, consulta):
    return pedir("GET", f"{BUSCA}{consulta}", BUSCA)


def codigos(resposta):
    return [e["codigo_cvm"] for e in resposta.json()["dados"]]


@pytest.mark.parametrize("termo", ["magazine", "MAGAZINE", "magazíne", "  Magazine   Luiza "])
def test_busca_sem_diferenciar_maiusculas_nem_acentos(pedir_com_base, termo):
    r = buscar(pedir_com_base, f"?busca={termo}")
    assert r.status_code == 200
    assert codigos(r) == ["022470"]
    assert r.json()["dados"][0]["nome"] == "MAGAZINE LUIZA SA"


def test_busca_por_parte_do_nome(pedir_com_base):
    r = buscar(pedir_com_base, "?busca=petro")
    assert codigos(r) == ["009512"]
    corpo = r.json()
    assert corpo["dados"][0]["nome"] == "PETRÓLEO BRASILEIRO S.A. - PETROBRAS"
    assert [a["ano"] for a in corpo["meta"]["arquivos"]] == [2023, 2024]


def test_busca_pelo_nome_comercial(pedir_com_base):
    # o nome comercial da PDG é "PDG REALTY SA EMPREENDIMENTOS E PARTS"; o nome é "... EMPREEND E PARTICIPACOES"
    assert codigos(buscar(pedir_com_base, "?busca=empreendimentos")) == ["020478"]


def test_busca_sem_resultado_e_lista_vazia(pedir_com_base):
    r = buscar(pedir_com_base, "?busca=xyzxyz")
    assert r.status_code == 200
    assert r.json()["dados"] == []
    assert r.json()["paginacao"] == {"pagina": 1, "itens": 20, "total": 0, "paginas": 0}


@pytest.mark.parametrize(("termo", "codigo", "nome_atual"), [
    # nomes usados nos índices dos DFP, diferentes do nome atual no cadastro (README das fixtures)
    ("bco brasil", "001023", "BANCO DO BRASIL S.A."),
    ("incorporadora s.a.", "020524", "EVEN CONSTRUTORA E INCORPORADORA S/A"),
])
def test_busca_por_nome_anterior_devolve_o_nome_atual(pedir_com_base, termo, codigo, nome_atual):
    r = buscar(pedir_com_base, f"?busca={termo}")
    assert codigos(r) == [codigo]
    empresa = r.json()["dados"][0]
    assert empresa["nome"] == nome_atual
    assert any(termo in nome.lower() for nome in empresa["nomes_anteriores"])


def test_busca_nao_atravessa_nomes_diferentes(pedir_com_base):
    # "s.a.|bco" juntaria o fim de um nome e o começo do seguinte na coluna de busca do Banco do Brasil
    assert buscar(pedir_com_base, "?busca=s.a.|bco").json()["dados"] == []


@pytest.mark.parametrize("termo", ["%%", "_a", "s_a", "100%"])
def test_curingas_sao_texto_comum(pedir_com_base, termo):
    # com LIKE, "%%" acharia todas e "s_a" acharia "s.a"
    assert buscar(pedir_com_base, f"?busca={termo.replace('%', '%25')}").json()["dados"] == []


@pytest.mark.parametrize("cnpj", ["47.960.950/0001-21", "47960950000121"])
def test_busca_por_cnpj(pedir_com_base, cnpj):
    r = buscar(pedir_com_base, f"?cnpj={cnpj}")
    assert codigos(r) == ["022470"]
    assert r.json()["dados"][0]["cnpj"] == "47960950000121"


def test_cnpj_sem_empresa_e_lista_vazia(pedir_com_base):
    assert buscar(pedir_com_base, "?cnpj=11111111000111").json()["dados"] == []


def test_paginacao(pedir_com_base):
    # "s.a" está nos 12 nomes; ordem por nome, depois código
    todas = buscar(pedir_com_base, "?busca=s.a&itens=100").json()
    assert todas["paginacao"] == {"pagina": 1, "itens": 100, "total": 12, "paginas": 1}
    nomes = [e["nome"] for e in todas["dados"]]
    assert nomes == sorted(nomes)

    primeira = buscar(pedir_com_base, "?busca=s.a&itens=2").json()
    assert primeira["paginacao"] == {"pagina": 1, "itens": 2, "total": 12, "paginas": 6}
    assert codigos_de(primeira) == codigos_de(todas)[:2]

    terceira = buscar(pedir_com_base, "?busca=s.a&itens=5&pagina=3").json()
    assert terceira["paginacao"] == {"pagina": 3, "itens": 5, "total": 12, "paginas": 3}
    assert codigos_de(terceira) == codigos_de(todas)[10:]

    alem = buscar(pedir_com_base, "?busca=s.a&itens=5&pagina=4")
    assert alem.status_code == 200
    assert alem.json()["dados"] == []
    assert alem.json()["paginacao"] == {"pagina": 4, "itens": 5, "total": 12, "paginas": 3}


def codigos_de(corpo):
    return [e["codigo_cvm"] for e in corpo["dados"]]


@pytest.mark.parametrize(("consulta", "campo"), [
    ("?busca=magazine&cnpj=47960950000121", "busca"),
    ("", "busca"),
    ("?busca=a", "busca"),
    ("?busca=%20a%20", "busca"),
    ("?busca=" + "x" * 101, "busca"),
    ("?cnpj=4796095000012", "cnpj"),
    ("?cnpj=47.960.950/0001-2x", "cnpj"),
    ("?busca=magazine&pagina=0", "pagina"),
    ("?busca=magazine&pagina=um", "pagina"),
    ("?busca=magazine&itens=0", "itens"),
    ("?busca=magazine&itens=101", "itens"),
])
def test_entradas_invalidas(pedir_com_base, consulta, campo):
    r = buscar(pedir_com_base, consulta)
    assert_problema(r, 400, "entrada-invalida")
    assert r.json()["erros"][0]["campo"] == campo


def test_busca_sem_base(pedir):
    r = buscar(pedir, "?busca=magazine")
    assert_problema(r, 404, "ano-nao-carregado")
    assert "POST /v1/cargas" in r.json()["detail"]


def test_empresa(pedir_com_base):
    r = pedir_com_base("GET", "/v1/empresas/20478", EMPRESA)
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["dados"] == {
        "codigo_cvm": "020478",
        "cnpj": "02950811000189",
        "nome": "PDG REALTY S.A. EMPREEND E PARTICIPACOES",
        "nome_comercial": "PDG REALTY SA EMPREENDIMENTOS E PARTS",
        "nomes_anteriores": ["PDG REALTY S.A. EMPREEND E PARTICIPACOES"],
        "situacao": "ATIVO",
        "setor": "Emp. Adm. Part. - Const. Civil, Mat. Const. e Decoração",
        "anos": [2023, 2024],
    }
    assert [a["ano"] for a in corpo["meta"]["arquivos"]] == [2023, 2024]


def test_empresa_so_com_um_ano(pedir_com_base):
    corpo = pedir_com_base("GET", "/v1/empresas/27839", EMPRESA).json()
    assert corpo["dados"]["anos"] == [2024]
    assert [a["ano"] for a in corpo["meta"]["arquivos"]] == [2024]


def test_empresa_cancelada(pedir_com_base):
    assert pedir_com_base("GET", "/v1/empresas/024066", EMPRESA).json()["dados"]["situacao"] == "CANCELADA"


def test_empresa_desconhecida(pedir_com_base):
    assert_problema(pedir_com_base("GET", "/v1/empresas/999999", EMPRESA), 404, "nao-encontrado")


@pytest.mark.parametrize("codigo", ["abc", "1234567"])
def test_codigo_invalido(pedir_com_base, codigo):
    r = pedir_com_base("GET", f"/v1/empresas/{codigo}", EMPRESA)
    assert_problema(r, 400, "entrada-invalida")


def test_empresa_sem_base(pedir):
    assert_problema(pedir("GET", "/v1/empresas/20478", EMPRESA), 404, "ano-nao-carregado")


def test_nenhuma_resposta_traz_dados_do_responsavel(pedir_com_base):
    # o validador recusa campos a mais; aqui conferimos também o texto das respostas
    textos = [
        buscar(pedir_com_base, "?busca=s.a&itens=100").text,
        *(pedir_com_base("GET", f"/v1/empresas/{c}", EMPRESA).text for c in ["9512", "22470", "24066"]),
    ]
    for texto in textos:
        for marcador in ["SINTETICO", "exemplo.invalid", "0000-0000", "data_registro", "busca"]:
            assert marcador not in texto
