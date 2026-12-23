"""Adaptador dos modelos de linguagem (LiteLLM + OpenRouter), com a chamada simulada (T028; research R5 e R6)."""

from __future__ import annotations

import math
from types import SimpleNamespace

import pytest

from rag_trilha.config import Configuracao, Segredo
from rag_trilha.modelos import ErroChaveAusente, ErroModelo, ModeloLiteLLM, Preco, criar_modelo

CHAVE = "sk-or-v1-segredo-de-teste-123"
PRECO = Preco(entrada_por_milhao=0.50, saida_por_milhao=1.50)
MENSAGENS = [{"role": "system", "content": "instruções"}, {"role": "user", "content": "pergunta"}]


def _resposta(texto="resposta", entrada=1200, saida=300, custo=None, fim="stop"):
    uso = SimpleNamespace(prompt_tokens=entrada, completion_tokens=saida)
    if custo is not None:
        uso.cost = custo
    escolha = SimpleNamespace(message=SimpleNamespace(content=texto), finish_reason=fim)
    return SimpleNamespace(choices=[escolha], usage=uso)


class ChamadaFalsa:
    def __init__(self, resposta=None, erro=None):
        self.resposta = resposta or _resposta(custo=0.00105)
        self.erro = erro
        self.argumentos = None

    def __call__(self, **argumentos):
        self.argumentos = argumentos
        if self.erro:
            raise self.erro
        return self.resposta


def _modelo(chamada, prazo=60.0):
    return ModeloLiteLLM("fornecedor/modelo-x", chave=Segredo(CHAVE), prazo_s=prazo, preco=PRECO, chamar=chamada)


def test_a_chamada_leva_o_modelo_temperatura_zero_e_o_prazo():
    chamada = ChamadaFalsa()
    _modelo(chamada, prazo=45).completar(MENSAGENS, max_tokens=400)
    a = chamada.argumentos
    assert a["model"] == "openrouter/fornecedor/modelo-x"
    assert a["temperature"] == 0
    assert a["max_tokens"] == 400
    assert a["timeout"] == 45
    assert a["messages"] == MENSAGENS
    assert a["api_key"] == CHAVE
    assert a["extra_body"] == {"usage": {"include": True}}  # o OpenRouter devolve o custo no uso


def test_custo_e_tokens_vem_da_resposta_do_provedor():
    r = _modelo(ChamadaFalsa(_resposta(texto="ok", entrada=1000, saida=200, custo=0.0008))).completar(MENSAGENS, max_tokens=300)
    assert r.texto == "ok"
    assert r.custo.usd == 0.0008 and r.custo.fonte == "provedor"
    assert r.custo.tokens_entrada == 1000 and r.custo.tokens_saida == 200


def test_sem_custo_do_provedor_o_custo_e_estimado_pelo_preco():
    r = _modelo(ChamadaFalsa(_resposta(entrada=1000, saida=200))).completar(MENSAGENS, max_tokens=300)
    assert r.custo.fonte == "estimado"
    assert r.custo.usd == pytest.approx(1000 * 0.50 / 1e6 + 200 * 1.50 / 1e6)


def test_estimativa_antes_da_chamada():
    modelo = _modelo(ChamadaFalsa())
    caracteres = sum(len(m["content"]) for m in MENSAGENS)
    esperado = math.ceil(caracteres / 3) * 0.50 / 1e6 + 400 * 1.50 / 1e6
    assert modelo.estimar(MENSAGENS, max_tokens=400) == pytest.approx(esperado)


@pytest.mark.parametrize("erro", [TimeoutError("prazo excedido"), RuntimeError(f"401 chave inválida: {CHAVE}")])
def test_erro_do_provedor_vira_erro_de_dominio_sem_a_chave(erro):
    with pytest.raises(ErroModelo) as capturado:
        _modelo(ChamadaFalsa(erro=erro)).completar(MENSAGENS, max_tokens=300)
    assert CHAVE not in str(capturado.value)
    assert CHAVE not in repr(capturado.value)
    assert capturado.value.__cause__ is None  # a exceção original, com a chave, não vai junto
    assert "fornecedor/modelo-x" in str(capturado.value)


def test_resposta_vazia_e_erro():
    vazia = _resposta(texto=None)
    with pytest.raises(ErroModelo, match="vazia"):
        _modelo(ChamadaFalsa(vazia)).completar(MENSAGENS, max_tokens=300)


def test_resposta_vazia_por_limite_diz_o_motivo_e_leva_o_custo():
    """Visto na rodada real: o raciocínio gastou o max_tokens inteiro e o texto veio vazio, mas a chamada foi cobrada."""
    vazia = _resposta(texto="", saida=300, custo=0.0004, fim="length")
    with pytest.raises(ErroModelo, match=r"vazia.*length.*300 de 300") as capturado:
        _modelo(ChamadaFalsa(vazia)).completar(MENSAGENS, max_tokens=300)
    assert capturado.value.custo.usd == pytest.approx(0.0004) and capturado.value.custo.fonte == "provedor"


def test_resposta_cortada_pelo_limite_fica_marcada():
    assert _modelo(ChamadaFalsa(_resposta(fim="length"))).completar(MENSAGENS, max_tokens=300).truncada is True
    assert _modelo(ChamadaFalsa(_resposta(fim="stop"))).completar(MENSAGENS, max_tokens=300).truncada is False


def test_a_chave_nao_aparece_no_modelo():
    modelo = _modelo(ChamadaFalsa())
    assert CHAVE not in repr(modelo) and CHAVE not in str(vars(modelo).get("_chave"))


def test_sem_chave_saida_2():
    configuracao = Configuracao.do_ambiente({})
    with pytest.raises(ErroChaveAusente) as erro:
        criar_modelo({"modelo": "fornecedor/modelo-x", "preco": {"entrada_por_milhao": 0.5, "saida_por_milhao": 1.5}}, configuracao)
    assert erro.value.saida == 2
    assert str(erro.value) == "defina OPENROUTER_API_KEY no .env"


def test_criar_modelo_com_a_chave_e_o_prazo_da_configuracao():
    configuracao = Configuracao.do_ambiente({"OPENROUTER_API_KEY": CHAVE, "RAG_TRILHA_PRAZO_MODELO_S": "30"})
    modelo = criar_modelo({"modelo": "fornecedor/modelo-x", "preco": {"entrada_por_milhao": 0.5, "saida_por_milhao": 1.5}}, configuracao)
    assert modelo.nome == "fornecedor/modelo-x" and modelo.prazo_s == 30
    assert modelo.preco == PRECO
