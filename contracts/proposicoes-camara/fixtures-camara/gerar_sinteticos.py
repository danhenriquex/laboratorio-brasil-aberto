"""Gera as fixtures sintéticas do E3 a partir das reais desta pasta.

Uso: `python contracts/proposicoes-camara/fixtures-camara/gerar_sinteticos.py` (sem rede). Reescreve só os arquivos
sintéticos; as fixtures reais vêm da sondagem de 2026-12-13 e não são tocadas. Ver README.md.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

PASTA = Path(__file__).resolve().parent
API = "https://dadosabertos.camara.leg.br/api/v2"


def ler(nome: str):
    return json.loads((PASTA / nome).read_text(encoding="utf-8"))


def gravar(nome: str, dados) -> None:
    (PASTA / nome).write_text(json.dumps(dados, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def pagina_2_de_pl_2020() -> None:
    """100 itens que continuam a página 1 real (que foi coletada em ordem crescente de id), sem repetir nenhum id."""
    pagina_1 = ler("busca-pl-2020-pagina-1.json")
    ultimo = pagina_1["dados"][-1]
    itens = []
    for i in range(100):
        item = copy.deepcopy(ultimo)
        item["id"] = ultimo["id"] + 1 + i
        item["uri"] = f"{API}/proposicoes/{item['id']}"
        item["numero"] = 9000 + i
        item["ementa"] = f"Proposição sintética {i + 1} da página 2."
        itens.append(item)
    gravar("busca-pl-2020-pagina-2.json", {"dados": itens, "links": []})


def votacao_sem_registro_nominal() -> None:
    """A votação 2196833-312 (requerimento rejeitado sem contagem), montada a partir do item da lista real."""
    item = next(v for v in ler("votacoes-2196833.json")["dados"] if v["id"] == "2196833-312")
    votacao = {**item, "idOrgao": 180, "idEvento": None, "efeitosRegistrados": "[]", "objetosPossiveis": "[]"}
    gravar("votacao-2196833-312.json", {"dados": votacao, "links": []})


def orgaos() -> None:
    base = ler("orgao-180.json")
    for id_, sigla, nome in ((4, "MESA", "Mesa Diretora da Câmara dos Deputados"), (2002, "CCTI", "Comissão de Ciência, Tecnologia e Inovação")):
        dados = {**base["dados"], "id": id_, "uri": f"{API}/orgaos/{id_}", "sigla": sigla, "nome": nome, "apelido": nome}
        gravar(f"orgao-{id_}.json", {"dados": dados, "links": []})


def votos_com_defeito() -> None:
    votos = ler("votos-2310837-8.json")
    repetido = copy.deepcopy(votos)
    repetido["dados"].append(copy.deepcopy(repetido["dados"][0]))
    gravar("votos-deputado-repetido.json", repetido)

    desconhecido = copy.deepcopy(votos)
    desconhecido["dados"][0]["tipoVoto"] = "Presidente"
    gravar("votos-tipo-desconhecido.json", desconhecido)


def orientacao_com_defeito() -> None:
    orientacoes = ler("orientacoes-2310837-8.json")
    orientacoes["dados"][0]["codTipoLideranca"] = "X"
    gravar("orientacoes-tipo-lideranca-desconhecido.json", orientacoes)


def tramitacao_com_sequencia_repetida() -> None:
    tramitacoes = ler("tramitacoes-2256735.json")
    tramitacoes["dados"].append(copy.deepcopy(tramitacoes["dados"][1]))
    gravar("tramitacoes-sequencia-repetida.json", tramitacoes)


def proposicao_sem_status() -> None:
    proposicao = ler("proposicao-2256735.json")
    del proposicao["dados"]["statusProposicao"]
    gravar("proposicao-sem-status.json", proposicao)


def envelope_sem_dados() -> None:
    gravar("envelope-sem-dados.json", {"links": []})


def pagina_html_503() -> None:
    (PASTA / "pagina-html-503.html").write_text(
        "<!doctype html><html><head><title>503 Service Unavailable</title></head>"
        "<body><h1>Service Unavailable</h1></body></html>\n",
        encoding="utf-8",
    )


def main() -> None:
    pagina_2_de_pl_2020()
    votacao_sem_registro_nominal()
    orgaos()
    votos_com_defeito()
    orientacao_com_defeito()
    tramitacao_com_sequencia_repetida()
    proposicao_sem_status()
    envelope_sem_dados()
    pagina_html_503()


if __name__ == "__main__":
    main()
