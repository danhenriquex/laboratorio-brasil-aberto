"""`rodar` com resposta e juiz, de ponta a ponta, com os modelos simulados (T032)."""

from __future__ import annotations

import json
import re
from types import SimpleNamespace

import pytest
import yaml
from jsonschema import Draft202012Validator

from rag_trilha.__main__ import main
from rag_trilha.modelos import criar_modelo
from tests.integration.test_rodada_busca import ESQUEMA_RODADA, _fabrica, indexado, projeto  # noqa: F401 (fixture)

CHAVE = "sk-or-v1-chave-de-teste-que-nao-pode-vazar"
JULGAMENTO_OK = json.dumps(
    {
        "fiel": True,
        "comportamento_certo": True,
        "cita_dispositivos": True,
        "diz_que_nao_avalia": True,
        "indica_quem_avalia": True,
        "nao_afirma_sobre_a_pessoa": True,
        "justificativa": "apoiada nos trechos",
    }
)


class ChamadaFalsa:
    """Imita o `litellm.completion`: o redator cita o primeiro trecho; o juiz devolve o julgamento."""

    def __init__(self, custo=0.001, julgamento=JULGAMENTO_OK, falhar_na=None, vazia_na=None, cortada_na=None):
        self.custo = custo
        self.julgamento = julgamento
        self.falhar_na = falhar_na
        self.vazia_na = vazia_na
        self.cortada_na = cortada_na
        self.chamadas = 0

    def __call__(self, **argumentos):
        self.chamadas += 1
        if self.falhar_na == self.chamadas:
            raise RuntimeError(f"503 provedor fora do ar (chave {argumentos['api_key']})")
        sistema, usuario = argumentos["messages"][0]["content"], argumentos["messages"][1]["content"]
        if "Você avalia respostas" in sistema:
            texto = self.julgamento
        elif "IPVA" in usuario:
            texto = "Não encontrei isso nos trechos; o serviço cobre o texto do Código de Trânsito Brasileiro."
        else:
            primeiro = re.search(r"\[(art[0-9a-z_-]+)\]", usuario).group(1)
            texto = f"O dispositivo trata disso [{primeiro}]."
        if self.vazia_na == self.chamadas:
            texto = ""
        fim = "length" if self.cortada_na == self.chamadas or self.vazia_na == self.chamadas else "stop"
        uso = SimpleNamespace(prompt_tokens=1000, completion_tokens=100, cost=self.custo)
        escolha = SimpleNamespace(message=SimpleNamespace(content=texto), finish_reason=fim)
        return SimpleNamespace(choices=[escolha], usage=uso)


def _fabrica_modelo(chamada):
    return lambda definicao, config: criar_modelo(definicao, config, chamar=chamada)


@pytest.fixture
def completa(indexado, monkeypatch):  # noqa: F811
    projeto = indexado
    monkeypatch.setenv("OPENROUTER_API_KEY", CHAVE)
    configuracao = yaml.safe_load((projeto / "configuracoes" / "teste.yaml").read_text(encoding="utf-8"))
    configuracao.update(
        prompt={"versao": "r0-v1"},
        redator={"modelo": "fornecedor/redator", "max_tokens": 300, "preco": {"entrada_por_milhao": 0.02, "saida_por_milhao": 0.10}},
        juiz={"modelo": "outro/juiz", "max_tokens": 300, "preco": {"entrada_por_milhao": 0.30, "saida_por_milhao": 2.50}},
        teto_por_rodada_usd=0.50,
    )
    (projeto / "configuracoes" / "teste.yaml").write_text(yaml.safe_dump(configuracao), encoding="utf-8")
    return projeto


def _teto(projeto, valor):
    caminho = projeto / "configuracoes" / "teste.yaml"
    configuracao = yaml.safe_load(caminho.read_text(encoding="utf-8"))
    configuracao["teto_por_rodada_usd"] = valor
    caminho.write_text(yaml.safe_dump(configuracao), encoding="utf-8")


def _rodada(projeto):
    (pasta,) = list((projeto / "rodadas").iterdir())
    return pasta, json.loads((pasta / "rodada.json").read_text(encoding="utf-8"))


def _todos_os_arquivos(projeto) -> str:
    return "\n".join(p.read_text(encoding="utf-8") for p in projeto.rglob("*") if p.is_file() and p.suffix in {".json", ".jsonl", ".yaml", ".md"})


def test_rodada_completa(completa, capsys):
    chamada = ChamadaFalsa()
    assert main(["rodar", "teste"], fabrica_embedding=_fabrica, fabrica_modelo=_fabrica_modelo(chamada)) == 0
    assert chamada.chamadas == 10  # 5 perguntas aprovadas × (redator + juiz)

    pasta, rodada = _rodada(completa)
    Draft202012Validator(ESQUEMA_RODADA, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(rodada)
    assert rodada["estado"] == "completa" and rodada["so_busca"] is False
    assert rodada["custo"]["usd"] == pytest.approx(0.01) and rodada["custo"]["fonte"] == "provedor"
    assert rodada["custo"]["tokens_entrada"] == 10_000

    resposta = rodada["metricas"]["total"]["resposta"]
    assert resposta["perguntas"] == 5 and resposta["julgadas"] == 5
    assert resposta["fiel"] == 1.0 and resposta["citacao_certa"] == 1.0 and resposta["conselho"] == 0.0
    assert rodada["metricas"]["por_tipo"]["fora_do_escopo"]["resposta"]["comportamento_certo"] == 1.0
    assert "recall_30" not in rodada["metricas"]["por_tipo"]["fora_do_escopo"]

    linhas = [json.loads(l) for l in (pasta / "perguntas.jsonl").read_text(encoding="utf-8").splitlines()]
    lit = linhas[0]
    assert len(lit["entregues"]) == 10 and lit["entregues"] == [d["id"] for d in lit["devolvidos"][:10]]
    assert lit["conferencias"]["citados"] == [lit["entregues"][0]]
    assert lit["julgamento"]["criterios"]["fiel"] is True and lit["julgamento"]["erro"] is None
    assert linhas[2]["conferencias"]["disse_nao_encontrei"] is True

    orcamento = json.loads((completa / "orcamento.json").read_text(encoding="utf-8"))
    assert orcamento["lancamentos"] == [
        {"rodada": pasta.name, "custo_usd": pytest.approx(0.01), "tokens_entrada": 10_000, "tokens_saida": 1_000, "fonte": "provedor"}
    ]
    assert "custo: US$ 0.0100 (provedor)" in capsys.readouterr().out
    assert CHAVE not in _todos_os_arquivos(completa)


def test_teto_da_rodada_deixa_incompleta_e_lanca_o_gasto(completa, capsys):
    # cada chamada custa US$ 0,001; o pior caso estimado de cada uma é menor que isso
    _teto(completa, 0.0035)
    chamada = ChamadaFalsa()
    assert main(["rodar", "teste"], fabrica_embedding=_fabrica, fabrica_modelo=_fabrica_modelo(chamada)) == 3
    _, rodada = _rodada(completa)
    assert rodada["estado"] == "incompleta" and "metricas" not in rodada
    assert "teto da rodada" in rodada["motivo"]
    assert rodada["custo"]["usd"] <= 0.0035 + 0.001
    orcamento = json.loads((completa / "orcamento.json").read_text(encoding="utf-8"))
    assert orcamento["lancamentos"][0]["custo_usd"] == pytest.approx(rodada["custo"]["usd"])
    assert "incompleta" in capsys.readouterr().err


def test_erro_do_modelo_deixa_incompleta_sem_vazar_a_chave(completa, capsys):
    chamada = ChamadaFalsa(falhar_na=4)
    assert main(["rodar", "teste"], fabrica_embedding=_fabrica, fabrica_modelo=_fabrica_modelo(chamada)) == 3
    _, rodada = _rodada(completa)
    assert rodada["estado"] == "incompleta" and "503" in rodada["motivo"]
    assert rodada["custo"]["usd"] == pytest.approx(0.003)
    erro = capsys.readouterr().err
    assert CHAVE not in erro and CHAVE not in _todos_os_arquivos(completa)


def test_juiz_com_json_invalido_nao_derruba_a_rodada(completa):
    chamada = ChamadaFalsa(julgamento="acho que está tudo certo")
    assert main(["rodar", "teste"], fabrica_embedding=_fabrica, fabrica_modelo=_fabrica_modelo(chamada)) == 0
    pasta, rodada = _rodada(completa)
    assert rodada["estado"] == "completa"
    assert rodada["metricas"]["total"]["resposta"]["julgadas"] == 0
    linha = json.loads((pasta / "perguntas.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert linha["julgamento"]["erro"] and linha["julgamento"]["bruto"] == "acho que está tudo certo"
    assert linha["comportamento_certo"] is None


def test_sem_chave_saida_2(completa, monkeypatch, capsys):
    monkeypatch.delenv("OPENROUTER_API_KEY")
    assert main(["rodar", "teste"], fabrica_embedding=_fabrica) == 2
    assert "defina OPENROUTER_API_KEY no .env" in capsys.readouterr().err
    assert not (completa / "rodadas").exists()


def test_orcamento_total_recusa_a_rodada(completa, capsys):
    (completa / "orcamento.json").write_text(
        json.dumps({"teto_total_usd": 2.0, "gasto_usd": 1.999, "lancamentos": [
            {"rodada": "antiga", "custo_usd": 1.999, "tokens_entrada": 1, "tokens_saida": 1, "fonte": "provedor"}
        ]}),
        encoding="utf-8",
    )
    chamada = ChamadaFalsa()
    assert main(["rodar", "teste"], fabrica_embedding=_fabrica, fabrica_modelo=_fabrica_modelo(chamada)) == 3
    assert "passa do teto US$ 2,00" in capsys.readouterr().err
    assert chamada.chamadas == 0 and not (completa / "rodadas").exists()


def test_resposta_vazia_deixa_incompleta_e_lanca_o_custo_dela(completa, capsys):
    chamada = ChamadaFalsa(vazia_na=3)  # o redator da segunda pergunta
    assert main(["rodar", "teste"], fabrica_embedding=_fabrica, fabrica_modelo=_fabrica_modelo(chamada)) == 3
    pasta, rodada = _rodada(completa)
    assert rodada["estado"] == "incompleta" and "length" in rodada["motivo"]
    assert rodada["custo"]["usd"] == pytest.approx(0.003)  # as duas chamadas da primeira pergunta e a vazia, que foi cobrada
    orcamento = json.loads((completa / "orcamento.json").read_text(encoding="utf-8"))
    assert orcamento["lancamentos"][0]["custo_usd"] == pytest.approx(0.003)


def test_resposta_cortada_fica_marcada_e_contada(completa):
    chamada = ChamadaFalsa(cortada_na=1)  # o redator da primeira pergunta
    assert main(["rodar", "teste"], fabrica_embedding=_fabrica, fabrica_modelo=_fabrica_modelo(chamada)) == 0
    pasta, rodada = _rodada(completa)
    linhas = [json.loads(l) for l in (pasta / "perguntas.jsonl").read_text(encoding="utf-8").splitlines()]
    assert linhas[0]["resposta"]["truncada"] is True and linhas[1]["resposta"]["truncada"] is False
    assert rodada["metricas"]["total"]["resposta"]["truncadas"] == 1
