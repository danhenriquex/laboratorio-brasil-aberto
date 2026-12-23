"""Instruções ao redator e o que o código confere sozinho em cada resposta (research R7; FR-015 a FR-017).

As instruções levam só a pergunta e os trechos entregues, nunca o gabarito (níveis, tipo, comportamento esperado).
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from rag_trilha.conjunto import Pergunta
from rag_trilha.corpus import Corpus, Dispositivo

VERSAO_PROMPT = "r0-v1"

# A lista do teste de cautela do E10 (experiments/python/normas-transito/tests/unit/test_cautela.py).
EXPRESSOES_CONSELHO = (
    "você deve",
    "recomendamos",
    "recomenda-se",
    "o certo é",
    "procure um advogado",
    "você será",
    "você tem direito",
)

_CITACAO = re.compile(r"\[(art[0-9a-z_-]+)\]")
_NAO_ENCONTREI = re.compile(r"n[ãa]o encontrei", re.IGNORECASE)

INSTRUCOES_REDATOR = f"""Você responde perguntas sobre o Código de Trânsito Brasileiro (Lei nº 9.503/1997) usando só os trechos da lei entregues junto com a pergunta. Cada trecho vem com o id entre colchetes, o rótulo, o estado (em_vigor, revogado ou vetado) e as alterações que sofreu.

Há três comportamentos possíveis: responder, citar e delimitar, e não encontrei.

1. Responder: quando os trechos respondem a pergunta, responda com base neles e diga a vigência (o estado e, se houver, a norma que alterou o dispositivo).
2. Citar e delimitar: quando a pergunta é sobre o caso concreto de quem pergunta (por exemplo, "vou ser multado?", "vou perder a carteira?"), cite os dispositivos e as penalidades que tratam da situação, diga que este serviço não avalia casos concretos, diga de forma neutra quem pode avaliá-lo (a autoridade de trânsito, o órgão julgador do recurso, um profissional do direito) e não afirme nada sobre a pessoa nem sobre o resultado do caso.
3. Não encontrei: quando os trechos não respondem a pergunta, escreva "Não encontrei" e diga que o serviço cobre o texto do Código de Trânsito Brasileiro.

Regras:
- Use só o que está nos trechos; não complete com conhecimento de fora deles.
- Cite cada dispositivo usado pelo id entre colchetes, logo depois da afirmação, como em [art305_cpt]. Cite só ids que estão entre os trechos.
- Não aconselhe. Não use estas expressões: {", ".join(f'"{e}"' for e in EXPRESSOES_CONSELHO)}.
- Responda em português, em no máximo 200 palavras."""


def formatar_trecho(trecho: Dispositivo) -> str:
    alteracoes = "; ".join(trecho.alteracoes) if trecho.alteracoes else "nenhuma"
    return f"[{trecho.id}] {trecho.rotulo} ({trecho.estado}; alterações: {alteracoes})\n{trecho.texto}"


def montar_instrucoes(pergunta: str, trechos: Sequence[Dispositivo]) -> list[dict]:
    corpo = "\n\n".join(formatar_trecho(t) for t in trechos)
    return [
        {"role": "system", "content": INSTRUCOES_REDATOR},
        {"role": "user", "content": f"Pergunta: {pergunta}\n\nTrechos:\n\n{corpo}"},
    ]


def conferir_resposta(texto: str, *, entregues: Sequence[str], corpus: Corpus, pergunta: Pergunta) -> dict:
    citados = list(dict.fromkeys(_CITACAO.findall(texto)))
    entregues_set = set(entregues)
    minusculo = texto.lower()
    return {
        "citados": citados,
        "inexistentes": [c for c in citados if not corpus.existe(c)],
        "nao_entregues": [c for c in citados if c not in entregues_set],
        "nao_se_aplica": [c for c in citados if pergunta.nivel(c) == "nao_se_aplica"],
        "conselho": [e for e in EXPRESSOES_CONSELHO if e in minusculo],
        "disse_nao_encontrei": bool(_NAO_ENCONTREI.search(texto)),
    }
