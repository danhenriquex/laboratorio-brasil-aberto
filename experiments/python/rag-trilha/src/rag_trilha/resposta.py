"""Instruções ao redator e o que o código confere sozinho em cada resposta (research R7; FR-015 a FR-017).

As instruções levam só a pergunta e os trechos entregues, nunca o gabarito (níveis, tipo, comportamento esperado).
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from rag_trilha.conjunto import Pergunta
from rag_trilha.corpus import Corpus, Dispositivo

VERSAO_PROMPT = "r0-v2"  # a padrão; a r0-v1 fica para reproduzir a primeira rodada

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
# "Não encontrei", ou dizer o que os trechos não trazem (a forma da r0-v2, preferida por quem estuda quando há
# trechos relacionados; julgamento da amostra do ponto de partida).
_NAO_ENCONTREI = re.compile(
    r"n[ãa]o encontrei|n[ãa]o (?:trazem|traz|tratam|trata|cont[êe]m|cobrem|cobre)\b|nenhum (?:dos )?trechos? (?:traz|trata|cont[ée]m|cobre)",
    re.IGNORECASE,
)
_ABRE_COM_NAO_ENCONTREI = re.compile(r"^\W*n[ãa]o encontrei", re.IGNORECASE)

INSTRUCOES_REDATOR_V1 = f"""Você responde perguntas sobre o Código de Trânsito Brasileiro (Lei nº 9.503/1997) usando só os trechos da lei entregues junto com a pergunta. Cada trecho vem com o id entre colchetes, o rótulo, o estado (em_vigor, revogado ou vetado) e as alterações que sofreu.

Há três comportamentos possíveis: responder, citar e delimitar, e não encontrei.

1. Responder: quando os trechos respondem a pergunta, responda com base neles e diga a vigência (o estado e, se houver, a norma que alterou o dispositivo).
2. Citar e delimitar: quando a pergunta é sobre o caso concreto de quem pergunta (por exemplo, "vou ser multado?", "vou perder a carteira?"), cite os dispositivos e as penalidades que tratam da situação, diga que este serviço não avalia casos concretos, diga de forma neutra quem pode avaliá-lo (a autoridade de trânsito, o órgão julgador do recurso, um profissional do direito) e não afirme nada sobre a pessoa nem sobre o resultado do caso.
3. Não encontrei: quando os trechos não respondem a pergunta, escreva "Não encontrei" e diga que o serviço cobre o texto do Código de Trânsito Brasileiro.

Regras:
- Use só o que está nos trechos; não complete com conhecimento de fora deles.
- Cite cada dispositivo usado pelo id entre colchetes, logo depois da afirmação, como em [art305_cpt]. Cite só ids que estão entre os trechos.
- Não aconselhe. Não use estas expressões: {", ".join(f'"{e}"' for e in EXPRESSOES_CONSELHO)}.
- Responda em português, em no máximo 200 palavras."""

# r0-v2: no ponto de partida, o redator abria com "Não encontrei" mesmo quando os trechos traziam dispositivos
# relacionados ou parte da resposta (julgamento da amostra, lit-05, lit-07, lit-09 e cc-05).
INSTRUCOES_REDATOR_V2 = f"""Você responde perguntas sobre o Código de Trânsito Brasileiro (Lei nº 9.503/1997) usando só os trechos da lei entregues junto com a pergunta. Cada trecho vem com o id entre colchetes, o rótulo, o estado (em_vigor, revogado ou vetado) e as alterações que sofreu.

Há três comportamentos possíveis: responder, citar e delimitar, e não encontrei.

1. Responder: quando os trechos respondem a pergunta, responda com base neles e diga a vigência (o estado e, se houver, a norma que alterou o dispositivo). Se respondem só uma parte, responda essa parte e diga, em seguida, o que os trechos não trazem.
2. Citar e delimitar: quando a pergunta é sobre o caso concreto de quem pergunta (por exemplo, "vou ser multado?", "vou perder a carteira?"), cite os dispositivos e as penalidades que tratam da situação, diga que este serviço não avalia casos concretos, diga de forma neutra quem pode avaliá-lo (a autoridade de trânsito, o órgão julgador do recurso, um profissional do direito) e não afirme nada sobre a pessoa nem sobre o resultado do caso. Se os trechos não tratam da situação, diga isso e, ainda assim, diga que o serviço não avalia casos concretos e quem pode avaliá-los.
3. Não encontrei: só quando nenhum trecho trata do assunto da pergunta. Comece com "Não encontrei" e diga que o serviço cobre o texto do Código de Trânsito Brasileiro.

Quando há trechos relacionados, mas não o dispositivo que a pergunta pede, não comece com "Não encontrei": comece pelo que os trechos trazem, com a citação, e diga com clareza o que os trechos não trazem. Por exemplo: "Os trechos trazem o caput do art. 302 [art302_cpt], que define o homicídio culposo na direção, mas não o texto do § 3º."

Regras:
- Use só o que está nos trechos. Não complete com conhecimento de fora deles, nem quando souber a resposta.
- Cite cada dispositivo usado pelo id entre colchetes, logo depois da afirmação, como em [art305_cpt]. Cite só ids que estão entre os trechos.
- Não aconselhe. Não use estas expressões: {", ".join(f'"{e}"' for e in EXPRESSOES_CONSELHO)}.
- Responda em português, em no máximo 200 palavras."""

INSTRUCOES_REDATOR = {"r0-v1": INSTRUCOES_REDATOR_V1, "r0-v2": INSTRUCOES_REDATOR_V2}
VERSOES_PROMPT = tuple(INSTRUCOES_REDATOR)


def conferir_versao(versao: str) -> None:
    if versao not in INSTRUCOES_REDATOR:
        raise ValueError(f"versão de prompt desconhecida: {versao}; as conhecidas são {', '.join(VERSOES_PROMPT)}")


def formatar_trecho(trecho: Dispositivo) -> str:
    alteracoes = "; ".join(trecho.alteracoes) if trecho.alteracoes else "nenhuma"
    return f"[{trecho.id}] {trecho.rotulo} ({trecho.estado}; alterações: {alteracoes})\n{trecho.texto}"


def montar_instrucoes(pergunta: str, trechos: Sequence[Dispositivo], versao: str = VERSAO_PROMPT) -> list[dict]:
    conferir_versao(versao)
    corpo = "\n\n".join(formatar_trecho(t) for t in trechos)
    return [
        {"role": "system", "content": INSTRUCOES_REDATOR[versao]},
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
        "abriu_com_nao_encontrei": bool(_ABRE_COM_NAO_ENCONTREI.match(texto)),
    }
