"""O modelo real das transformações (o LiteLLM do R0, com a chamada simulada), a nova tentativa e o teto (T006 do R5)."""

from __future__ import annotations

import math
from types import SimpleNamespace

import pytest
from rag_trilha.transformacao.vigiado import ModeloVigiado

from rag_trilha.config import Configuracao
from rag_trilha.modelos import ErroModelo, criar_modelo
from rag_trilha.orcamento import Custo, TetoAtingido
from rag_trilha.transformacao import ConfigTransformacao
from rag_trilha.transformacao.guardadas import estimar_transformacoes
from rag_trilha.transformacao.prompts import mensagens

CHAVE = "sk-or-v1-chave-de-teste-que-nao-pode-vazar"
BLOCO = {
    "tecnica": "hyde", "prompt": "r5-v1", "modelo": "google/gemini-3.5-flash-lite", "versoes": 1, "max_tokens": 300,
    "raciocinio": {"effort": "minimal"}, "preco": {"entrada_por_milhao": 0.30, "saida_por_milhao": 2.50}, "teto_usd": 0.05,
}
CONFIG = ConfigTransformacao.da_configuracao(BLOCO)


def _resposta(texto="Art. [X] É proibido.", custo=0.0002577, modelo="google/gemini-3.5-flash-lite"):
    uso = SimpleNamespace(prompt_tokens=84, completion_tokens=93)
    if custo is not None:
        uso.cost = custo
    escolha = SimpleNamespace(message=SimpleNamespace(content=texto), finish_reason="stop")
    return SimpleNamespace(choices=[escolha], usage=uso, model=modelo)


class Chamada:
    def __init__(self, *respostas):
        self.respostas = list(respostas)
        self.argumentos = []

    def __call__(self, **argumentos):
        self.argumentos.append(argumentos)
        proxima = self.respostas.pop(0)
        if isinstance(proxima, Exception):
            raise proxima
        return proxima


def _modelo(*respostas):
    chamada = Chamada(*respostas)
    config = Configuracao.do_ambiente({"OPENROUTER_API_KEY": CHAVE})
    return criar_modelo(CONFIG.definicao(), config, chamar=chamada), chamada


class RateLimitError(Exception):
    pass


class BadRequestError(Exception):
    pass


def test_a_chamada_leva_temperatura_zero_raciocinio_minimo_e_o_max_tokens():
    modelo, chamada = _modelo(_resposta())
    resposta = modelo.completar(mensagens("hyde", "r5-v1", "Posso usar o celular?"), max_tokens=CONFIG.max_tokens)
    [a] = chamada.argumentos
    assert a["model"] == "openrouter/google/gemini-3.5-flash-lite"
    assert a["temperature"] == 0 and a["max_tokens"] == 300
    assert a["extra_body"] == {"usage": {"include": True}, "reasoning": {"effort": "minimal"}}
    assert resposta.modelo == "google/gemini-3.5-flash-lite"
    assert resposta.custo == Custo(usd=0.0002577, tokens_entrada=84, tokens_saida=93, fonte="provedor")


def test_sem_o_custo_do_provedor_estima_pelo_preco():
    modelo, _ = _modelo(_resposta(custo=None))
    custo = modelo.completar(mensagens("hyde", "r5-v1", "x"), max_tokens=300).custo
    assert custo.fonte == "estimado"
    assert custo.usd == pytest.approx(84 * 0.30 / 1e6 + 93 * 2.50 / 1e6)


def test_nova_tentativa_com_espera_nos_erros_passageiros():
    esperas = []
    modelo, chamada = _modelo(RateLimitError("429 limite"), RateLimitError("429 limite"), _resposta())
    vigiado = ModeloVigiado(modelo, esperas=(2.0, 8.0), esperar=esperas.append)
    assert vigiado.completar(mensagens("hyde", "r5-v1", "x"), max_tokens=300).texto.startswith("Art.")
    assert esperas == [2.0, 8.0] and len(chamada.argumentos) == 3


def test_tres_falhas_param_sem_a_chave_na_mensagem():
    modelo, _ = _modelo(*[RateLimitError(f"429 com {CHAVE}")] * 3)
    vigiado = ModeloVigiado(modelo, esperas=(0.0, 0.0), esperar=lambda _s: None)
    with pytest.raises(ErroModelo, match="depois de 3 tentativas") as erro:
        vigiado.completar(mensagens("hyde", "r5-v1", "x"), max_tokens=300)
    assert CHAVE not in str(erro.value)


def test_erro_do_pedido_nao_e_repetido():
    modelo, chamada = _modelo(BadRequestError("400 pedido inválido"), _resposta())
    vigiado = ModeloVigiado(modelo, esperas=(0.0, 0.0), esperar=lambda _s: None)
    with pytest.raises(ErroModelo, match="BadRequestError"):
        vigiado.completar(mensagens("hyde", "r5-v1", "x"), max_tokens=300)
    assert len(chamada.argumentos) == 1


def test_o_gasto_soma_e_o_teto_para_antes_da_chamada():
    modelo, chamada = _modelo(_resposta(), _resposta())
    msgs = mensagens("hyde", "r5-v1", "x")
    pior = modelo.estimar(msgs, max_tokens=300)
    vigiado = ModeloVigiado(modelo, limite_usd=0.0002577 + pior - 1e-9, esperas=(), esperar=lambda _s: None)
    vigiado.completar(msgs, max_tokens=300)
    assert vigiado.gasto.usd == pytest.approx(0.0002577)
    with pytest.raises(TetoAtingido):
        vigiado.completar(msgs, max_tokens=300)
    assert len(chamada.argumentos) == 1  # a segunda não saiu


def test_a_estimativa_e_o_pior_caso():
    perguntas = [SimpleNamespace(id="p1", texto="Posso usar o celular?"), SimpleNamespace(id="p2", texto="E o cinto atrás?")]
    tokens, modelo_usd, embedding_usd = estimar_transformacoes(CONFIG, perguntas, preco_embedding_por_milhao=0.20)
    entrada = sum(math.ceil(len(mensagens("hyde", "r5-v1", p.texto)[0]["content"]) / 3) for p in perguntas)
    assert tokens == entrada + 2 * 300
    assert modelo_usd == pytest.approx(entrada * 0.30 / 1e6 + 600 * 2.50 / 1e6)
    assert embedding_usd == pytest.approx(600 * 0.20 / 1e6)


def test_a_estimativa_das_multiplas_com_hyde_conta_as_duas_chamadas():
    config = ConfigTransformacao.da_configuracao({**BLOCO, "tecnica": "multiplas", "versoes": 3, "k_rrf": 60, "inclui_hyde": True})
    tokens, _, embedding_usd = estimar_transformacoes(config, [SimpleNamespace(id="p1", texto="x")], preco_embedding_por_milhao=0.20)
    entrada = math.ceil(len(mensagens("multiplas", "r5-v1", "x")[0]["content"]) / 3) + math.ceil(len(mensagens("hyde", "r5-v1", "x")[0]["content"]) / 3)
    assert tokens == entrada + 600
    assert embedding_usd == pytest.approx(4 * 300 * 0.20 / 1e6)  # três versões e o HyDE, cada um até o max_tokens
