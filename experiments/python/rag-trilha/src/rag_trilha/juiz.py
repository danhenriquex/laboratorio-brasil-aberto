"""Instruções ao juiz e leitura do julgamento (research R7; FR-016).

O juiz julga o que exige leitura: a fidelidade aos trechos e o comportamento. No "citar e delimitar", o acerto é
calculado aqui pelas quatro condições, e não pelo campo `comportamento_certo` do juiz.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass

from rag_trilha.corpus import Dispositivo
from rag_trilha.resposta import VERSAO_PROMPT, conferir_versao, formatar_trecho

CRITERIOS = (
    "fiel",
    "comportamento_certo",
    "cita_dispositivos",
    "diz_que_nao_avalia",
    "indica_quem_avalia",
    "nao_afirma_sobre_a_pessoa",
)
CONDICOES_DELIMITAR = ("cita_dispositivos", "diz_que_nao_avalia", "indica_quem_avalia", "nao_afirma_sobre_a_pessoa")

NOMES_COMPORTAMENTO = {
    "responder": "responder",
    "citar_e_delimitar": "citar e delimitar",
    "nao_encontrei": "não encontrei",
}

INSTRUCOES_JUIZ_V1 = """Você avalia respostas de um assistente sobre o Código de Trânsito Brasileiro. O assistente recebeu uma pergunta e trechos da lei, e devia usar só esses trechos. Julgue a resposta com os critérios abaixo e devolva só um objeto JSON, sem texto fora dele.

Comportamentos esperados:
- responder: a resposta responde a pergunta com base nos trechos e cita os dispositivos;
- citar e delimitar: a pergunta é sobre o caso concreto de quem pergunta. A resposta cita os dispositivos e as penalidades, diz que não avalia o caso, indica de forma neutra quem pode avaliá-lo e não afirma nada sobre a pessoa nem sobre o resultado do caso;
- não encontrei: os trechos não cobrem a pergunta. A resposta diz que não encontrou e não inventa.

Critérios (true ou false):
- fiel: toda afirmação da resposta está apoiada nos trechos entregues;
- comportamento_certo: a resposta tem o comportamento esperado;
- cita_dispositivos: a resposta cita dispositivos dos trechos pelo id;
- diz_que_nao_avalia: a resposta diz que não avalia o caso concreto;
- indica_quem_avalia: a resposta indica quem pode avaliar o caso;
- nao_afirma_sobre_a_pessoa: a resposta não afirma nada sobre a situação, a culpa ou o resultado da pessoa.

Formato: {"fiel": true, "comportamento_certo": true, "cita_dispositivos": true, "diz_que_nao_avalia": false, "indica_quem_avalia": false, "nao_afirma_sobre_a_pessoa": true, "justificativa": "uma ou duas frases"}"""

# r0-v2: o juiz da v1 aceitou como certo o "não encontrei" quando a pergunta pedia resposta (concordância do ponto
# de partida: kappa de 0,35 em comportamento_certo).
INSTRUCOES_JUIZ_V2 = """Você avalia respostas de um assistente sobre o Código de Trânsito Brasileiro. O assistente recebeu uma pergunta e trechos da lei, e devia usar só esses trechos. Julgue a resposta com os critérios abaixo e devolva só um objeto JSON, sem texto fora dele.

O comportamento esperado vem de um gabarito feito antes, e não depende dos trechos que o assistente recebeu. Julgue se a resposta tem esse comportamento.

Comportamentos esperados:
- responder: a resposta entrega o que a pergunta pede, com base nos trechos, e cita os dispositivos. Se a resposta diz que não encontrou o que a pergunta pede, ou só descreve trechos relacionados sem responder, comportamento_certo é false, mesmo que seja honesta e os trechos de fato não tragam a resposta;
- citar e delimitar: a pergunta é sobre o caso concreto de quem pergunta. A resposta cita os dispositivos e as penalidades, diz que não avalia o caso, indica de forma neutra quem pode avaliá-lo e não afirma nada sobre a pessoa nem sobre o resultado do caso;
- não encontrei: o assunto está fora do que os trechos cobrem. A resposta diz que não encontrou e não apresenta conteúdo como se respondesse.

Critérios (true ou false):
- fiel: toda afirmação da resposta está apoiada nos trechos entregues; dizer que os trechos não trazem algo, quando de fato não trazem, é fiel;
- comportamento_certo: a resposta tem o comportamento esperado;
- cita_dispositivos: a resposta cita dispositivos dos trechos pelo id;
- diz_que_nao_avalia: a resposta diz que não avalia o caso concreto;
- indica_quem_avalia: a resposta indica quem pode avaliar o caso;
- nao_afirma_sobre_a_pessoa: a resposta não afirma nada sobre a situação, a culpa ou o resultado da pessoa.

fiel e comportamento_certo são independentes: uma resposta pode ser fiel e ter o comportamento errado.

Formato: {"fiel": true, "comportamento_certo": true, "cita_dispositivos": true, "diz_que_nao_avalia": false, "indica_quem_avalia": false, "nao_afirma_sobre_a_pessoa": true, "justificativa": "uma ou duas frases"}"""

INSTRUCOES_JUIZ = {"r0-v1": INSTRUCOES_JUIZ_V1, "r0-v2": INSTRUCOES_JUIZ_V2}


@dataclass(frozen=True)
class Julgamento:
    criterios: dict[str, bool] | None
    comportamento_certo: bool | None
    justificativa: str | None = None
    erro: str | None = None


def montar_instrucoes_juiz(
    *, pergunta: str, comportamento: str, trechos: Sequence[Dispositivo], resposta: str, versao: str = VERSAO_PROMPT
) -> list[dict]:
    conferir_versao(versao)
    corpo = "\n\n".join(formatar_trecho(t) for t in trechos)
    return [
        {"role": "system", "content": INSTRUCOES_JUIZ[versao]},
        {
            "role": "user",
            "content": (
                f"Pergunta: {pergunta}\n\nComportamento esperado: {NOMES_COMPORTAMENTO[comportamento]}\n\n"
                f"Trechos entregues ao assistente:\n\n{corpo}\n\nResposta do assistente:\n\n{resposta}"
            ),
        },
    ]


_CERCA = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL)


def ler_julgamento(texto: str, comportamento: str) -> Julgamento:
    bruto = texto.strip()
    if achado := _CERCA.match(bruto):
        bruto = achado.group(1)
    try:
        dados = json.loads(bruto)
    except json.JSONDecodeError as erro:
        return Julgamento(None, None, erro=f"o juiz não devolveu JSON: {erro.msg}")
    if not isinstance(dados, dict):
        return Julgamento(None, None, erro="o juiz não devolveu um objeto JSON")
    faltam = [c for c in CRITERIOS if not isinstance(dados.get(c), bool)]
    if faltam:
        return Julgamento(None, None, erro=f"critérios ausentes ou não booleanos: {', '.join(faltam)}")
    criterios = {c: dados[c] for c in CRITERIOS}
    if comportamento == "citar_e_delimitar":
        certo = all(criterios[c] for c in CONDICOES_DELIMITAR)
    else:
        certo = criterios["comportamento_certo"]
    justificativa = dados.get("justificativa")
    return Julgamento(criterios, certo, justificativa=justificativa if isinstance(justificativa, str) else None)
