"""As notas guardadas do reranker: gravar, retomar, validar e conferir (FR-005 do R4)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from rag_trilha.orcamento import Custo
from rag_trilha.reranker import Avaliacao, ConfigReranker, ErroReranker
from rag_trilha.reranker.falso import RerankerFalso
from rag_trilha.reranker.notas import (
    Leitura,
    carregar_reaproveitadas,
    conferir_notas,
    ler_notas,
    reranquear,
)

CONFIG = ConfigReranker.da_configuracao(
    {"modelo": "falso", "fornecedor": "falso", "leitura": "artigo", "candidatos": 2, "limite_tokens": 512}
)
PERGUNTAS = [SimpleNamespace(id="p1", texto="multa por estacionar"), SimpleNamespace(id="p2", texto="socorro à vítima")]
ARTIGOS = {"art1": "estacionar em local proibido: multa", "art2": "prestar socorro à vítima", "art3": "outro"}
DISPOSITIVOS = {"art1_cpt": ARTIGOS["art1"], "art2_cpt": ARTIGOS["art2"], "art3_cpt": ARTIGOS["art3"]}


def _candidatos(pergunta):
    return ["art1", "art2"], ["art1_cpt", "art2_cpt"]


def _reranquear(tmp_path, **extra):
    argumentos = {
        "nome": "r4-teste", "config_reranker": CONFIG, "reranker": RerankerFalso(), "perguntas": PERGUNTAS,
        "candidatos_da_pergunta": _candidatos, "texto_do_artigo": ARTIGOS, "texto_do_dispositivo": DISPOSITIVOS,
        "versao_corpus": "c1", "versao_conjunto": 1, "dir_notas": tmp_path, "agora": datetime(2026, 12, 27, tzinfo=UTC),
        "progresso": lambda _texto: None,
    }
    argumentos.update(extra)
    return reranquear(**argumentos)


def test_grava_notas_completas_e_validas(tmp_path):
    notas = _reranquear(tmp_path)
    assert notas["estado"] == "completa"
    gravadas = ler_notas(tmp_path / "r4-teste.json")  # valida pelo esquema
    assert [p["pergunta"] for p in gravadas["perguntas"]] == ["p1", "p2"]
    p1 = gravadas["perguntas"][0]
    assert p1["candidatos"] == ["art1", "art2"]
    assert [(par["id"], par["artigo"]) for par in p1["pares"]] == [("art1", "art1"), ("art2", "art2")]
    assert p1["pares"][0]["nota"] > p1["pares"][1]["nota"]  # "multa" e "estacionar" em comum com o art1
    assert gravadas["reranker"]["leitura"] == "artigo"
    assert gravadas["custo"] == {"usd": 0.0, "fonte": "nenhum"}


def test_ate_deixa_incompleta_e_retoma(tmp_path):
    chamadas = []

    class Contador(RerankerFalso):
        def avaliar(self, pergunta, textos):
            chamadas.append(pergunta)
            return super().avaliar(pergunta, textos)

    assert _reranquear(tmp_path, reranker=Contador(), ate=1)["estado"] == "incompleta"
    notas = _reranquear(tmp_path, reranker=Contador())
    assert notas["estado"] == "completa"
    assert chamadas == ["multa por estacionar", "socorro à vítima"]  # a p1 não foi avaliada de novo


def test_completas_nao_refaz_sem_refazer(tmp_path):
    _reranquear(tmp_path)
    chamadas = []

    class Contador(RerankerFalso):
        def avaliar(self, pergunta, textos):
            chamadas.append(pergunta)
            return super().avaliar(pergunta, textos)

    _reranquear(tmp_path, reranker=Contador())
    assert chamadas == []
    _reranquear(tmp_path, reranker=Contador(), refazer=True)
    assert len(chamadas) == 2


def test_falha_no_meio_grava_incompleta(tmp_path):
    class Quebra(RerankerFalso):
        def avaliar(self, pergunta, textos):
            if pergunta == "socorro à vítima":
                raise ErroReranker("o rerank falhou")
            return super().avaliar(pergunta, textos)

    with pytest.raises(ErroReranker):
        _reranquear(tmp_path, reranker=Quebra())
    gravadas = ler_notas(tmp_path / "r4-teste.json")
    assert gravadas["estado"] == "incompleta"
    assert [p["pergunta"] for p in gravadas["perguntas"]] == ["p1"]


def test_retomar_notas_de_outra_versao_recusa(tmp_path):
    _reranquear(tmp_path, ate=1)
    with pytest.raises(ErroReranker, match="versão"):
        _reranquear(tmp_path, versao_corpus="c2")


def test_ler_notas_ausentes_ou_invalidas(tmp_path):
    with pytest.raises(ErroReranker, match="reranquear"):
        ler_notas(tmp_path / "nada.json")
    (tmp_path / "ruim.json").write_text(json.dumps({"configuracao": "x"}), encoding="utf-8")
    with pytest.raises(ErroReranker, match="esquema"):
        ler_notas(tmp_path / "ruim.json")


def test_conferir_notas(tmp_path):
    notas = _reranquear(tmp_path)
    conferir_notas(notas, nome="r4-teste", versao_corpus="c1", versao_conjunto=1, ids=["p1", "p2"])
    with pytest.raises(ErroReranker, match="outra versão"):
        conferir_notas(notas, nome="r4-teste", versao_corpus="c2", versao_conjunto=1, ids=["p1", "p2"])
    with pytest.raises(ErroReranker, match="p3"):
        conferir_notas(notas, nome="r4-teste", versao_corpus="c1", versao_conjunto=1, ids=["p1", "p3"])
    incompletas = _reranquear(tmp_path / "outra", ate=1)
    with pytest.raises(ErroReranker, match="não estão completas"):
        conferir_notas(incompletas, nome="r4-teste", versao_corpus="c1", versao_conjunto=1, ids=["p1", "p2"])


# --- R5: a pergunta lida, as versões e o reaproveitamento das notas do R4 (T010) ---


class Gravador(RerankerFalso):
    """O falso, guardando o que leu e cobrando um valor fixo por par."""

    def __init__(self, usd_por_par: float = 0.0, versao: str = "falso") -> None:
        super().__init__()
        self.lidas: list[tuple[str, list[str]]] = []
        self.usd_por_par = usd_por_par
        self._versao = versao

    @property
    def versao(self):
        return self._versao

    def avaliar(self, pergunta, textos):
        self.lidas.append((pergunta, list(textos)))
        base = super().avaliar(pergunta, textos)
        usd = self.usd_por_par * len(textos)
        return Avaliacao(base.notas, base.cortados, Custo(usd, 0, 0, "provedor") if usd else base.custo)


def _r4(tmp_path, **extra):
    """As notas do R4: art1 e art2 nas duas perguntas, a US$ 0,001 por par."""
    return _reranquear(tmp_path, reranker=Gravador(usd_por_par=0.001), **extra)


def _reaproveitadas(tmp_path, **extra):
    argumentos = {"config_reranker": CONFIG, "versao_corpus": "c1", "versao_conjunto": 1, "dir_notas": tmp_path}
    return carregar_reaproveitadas("r4-teste", **(argumentos | extra))


def test_reaproveita_os_pares_do_r4_e_paga_so_os_novos(tmp_path):
    _r4(tmp_path)
    gravador = Gravador(usd_por_par=0.001)
    notas = _reranquear(
        tmp_path, nome="r5-original", reranker=gravador, reaproveitadas=_reaproveitadas(tmp_path),
        candidatos_da_pergunta=lambda p: (["art3", "art1"], ["art3_cpt", "art1_cpt"]) if p.id == "p1" else (["art1", "art2"], ["art1_cpt", "art2_cpt"]),
        pergunta_lida="original", transformacao="hyde-r5-v1-falso",
    )
    gravadas = ler_notas(tmp_path / "r5-original.json")  # valida pelo esquema
    assert gravadas["reranker"]["pergunta"] == "original" and gravadas["transformacao"] == "hyde-r5-v1-falso"
    # na p1 só o art3 é novo; na p2 os dois vieram do R4 e nada foi chamado
    assert gravador.lidas == [("multa por estacionar", [ARTIGOS["art3"]])]
    p1, p2 = notas["perguntas"]
    assert [(par["id"], par.get("reaproveitado", False)) for par in p1["pares"]] == [("art3", False), ("art1", True)]
    r4 = {par["id"]: par["nota"] for par in ler_notas(tmp_path / "r4-teste.json")["perguntas"][0]["pares"]}
    assert p1["pares"][1]["nota"] == r4["art1"]
    assert all(par["reaproveitado"] for par in p2["pares"])
    # o que foi pago agora, e o que os reaproveitados custaram no R4 (pela fração dos pares)
    assert p1["custo_usd"] == pytest.approx(0.001) and p1["custo_reaproveitado_usd"] == pytest.approx(0.001)
    assert p2["custo_usd"] == 0 and p2["custo_reaproveitado_usd"] == pytest.approx(0.002)
    assert notas["custo"]["usd"] == pytest.approx(0.001)
    # sem chamada, a latência é a do R4 para essa pergunta
    assert p2["latencia_ms"] == ler_notas(tmp_path / "r4-teste.json")["perguntas"][1]["latencia_ms"]


def test_le_o_texto_transformado_sem_reaproveitar(tmp_path):
    _r4(tmp_path)
    gravador = Gravador()
    transformados = {"p1": "estacionar proibido multa"}

    def leituras(pergunta):
        if pergunta.id in transformados:
            return [Leitura(transformados[pergunta.id], original=False)]
        return [Leitura(pergunta.texto)]

    notas = _reranquear(tmp_path, nome="r5-transformada", reranker=gravador, reaproveitadas=_reaproveitadas(tmp_path),
                        leituras_da_pergunta=leituras, pergunta_lida="transformada")
    assert gravador.lidas == [("estacionar proibido multa", [ARTIGOS["art1"], ARTIGOS["art2"]])]  # a p2 reaproveitou tudo
    assert not any(par.get("reaproveitado") for par in notas["perguntas"][0]["pares"])
    assert all(par["reaproveitado"] for par in notas["perguntas"][1]["pares"])


def test_multiplas_dao_uma_nota_por_versao(tmp_path):
    _r4(tmp_path)
    gravador = Gravador()

    def leituras(pergunta):
        return [Leitura(pergunta.texto, versao=0), Leitura("socorro", versao=1, original=False), Leitura("multa", versao=2, original=False)]

    notas = _reranquear(tmp_path, nome="r5-multiplas", reranker=gravador, reaproveitadas=_reaproveitadas(tmp_path),
                        leituras_da_pergunta=leituras, pergunta_lida="transformada")
    ler_notas(tmp_path / "r5-multiplas.json")
    assert [l[0] for l in gravador.lidas] == ["socorro", "multa", "socorro", "multa"]  # a versão 0 veio do R4
    p1 = notas["perguntas"][0]
    assert [(par["id"], par["versao"]) for par in p1["pares"]] == [
        ("art1", 0), ("art2", 0), ("art1", 1), ("art2", 1), ("art1", 2), ("art2", 2)
    ]
    assert [par.get("reaproveitado", False) for par in p1["pares"]] == [True, True, False, False, False, False]


def test_a_nota_do_artigo_e_a_maior_entre_as_versoes():
    from rag_trilha.reranker.leitura import notas_dos_artigos

    pares = [("art1", "art1", 0.2), ("art2", "art2", 0.9), ("art1", "art1", 0.7), ("art2", "art2", 0.1)]
    assert notas_dos_artigos(pares) == {"art1": 0.7, "art2": 0.9}


def test_reaproveitar_recusa_outro_reranker_ou_versao(tmp_path):
    _r4(tmp_path)
    outro = ConfigReranker.da_configuracao(
        {"modelo": "falso", "fornecedor": "falso", "leitura": "artigo", "candidatos": 5, "limite_tokens": 512}
    )
    with pytest.raises(ErroReranker, match="não dá para reaproveitar"):
        _reaproveitadas(tmp_path, config_reranker=outro)
    with pytest.raises(ErroReranker, match="não dá para reaproveitar"):
        _reaproveitadas(tmp_path, versao_corpus="c2")
    _reranquear(tmp_path / "incompletas", ate=1)
    with pytest.raises(ErroReranker, match="não dá para reaproveitar"):
        _reaproveitadas(tmp_path / "incompletas")
    # a versão do modelo só se sabe na primeira chamada: outra versão recusa ali, sem gravar nota misturada
    with pytest.raises(ErroReranker, match="não dá para reaproveitar"):
        _reranquear(tmp_path, nome="r5-outra", reranker=Gravador(versao="rerank-9"), reaproveitadas=_reaproveitadas(tmp_path),
                    candidatos_da_pergunta=lambda p: (["art3", "art1"], ["art3_cpt", "art1_cpt"]))
    assert not (tmp_path / "r5-outra.json").exists() or ler_notas(tmp_path / "r5-outra.json")["perguntas"] == []


def test_retomar_com_outra_pergunta_lida_recusa(tmp_path):
    _reranquear(tmp_path, nome="r5-x", ate=1, pergunta_lida="original")
    with pytest.raises(ErroReranker, match="refazer"):
        _reranquear(tmp_path, nome="r5-x", pergunta_lida="transformada")
