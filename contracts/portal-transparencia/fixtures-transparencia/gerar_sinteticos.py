"""Gera as fixtures do E6 a partir da sondagem de 2026-12-13.

Copia as respostas reais com nomes estáveis e deriva os casos sintéticos. Rode da raiz do repositório:

    python3 contracts/portal-transparencia/fixtures-transparencia/gerar_sinteticos.py

Nada aqui usa a chave da fonte.
"""

from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SD = AQUI.parents[2] / "specs" / "009-portal-transparencia" / "sondagem-2026-12-13"

REAIS = {
    "tipos-transferencia.json": "tipos-transferencia.json",
    "transferencias-jp-202410.json": "mes-completo-jp-202410.json",
    "transferencias-peq-202410.json": "mes-completo-peq-202410.json",
    "transferencias-sp-202410.json": "mes-completo-sp-202410.json",
    "lista-vazia.json": "transf-jp-futuro.json",
    "erro-mes-invalido-400.json": "transf-mes-invalido.json",
    "erro-chave-errada-401.json": "transf-chave-errada.json",
    "beneficio-novo-bolsa-familia-jp-202410.json": "nbf-jp-202410.json",
    "beneficio-bpc-jp-202410.json": "bpc-jp-202410.json",
    "beneficio-seguro-defeso-jp-202410.json": "defeso-jp-202410.json",
    "beneficio-pe-de-meia-jp-202410.json": "pedemeia-jp-202410.json",
}


def ler(nome: str):
    return json.loads((AQUI / nome).read_text(encoding="utf-8"))


def gravar(nome: str, dados) -> None:
    (AQUI / nome).write_text(json.dumps(dados, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main() -> None:
    for destino, origem in REAIS.items():
        shutil.copyfile(SD / origem, AQUI / destino)

    # A sondagem gravou o 401 sem chave decodificado; a fonte o serve em ISO-8859-1. Regravado nos bytes originais.
    texto = (
        '{\n "Erro na API": "Chave de API não informada! Para obter a chave acesse '
        'http://www.portaldatransparencia.gov.br/api-de-dados/cadastrar-email"\n}\n'
    )
    (AQUI / "erro-sem-chave-401.txt").write_bytes(texto.encode("iso-8859-1"))

    jp = ler("transferencias-jp-202410.json")
    base = jp[0]

    novo = copy.deepcopy(jp[:3])
    novo[2]["tipoTransferencia"] = "Tipo Novo"
    gravar("transferencias-tipo-desconhecido.json", novo)

    negativo = copy.deepcopy(base)
    negativo["id"] = 900000001
    negativo["valor"] = "-1.234,56"
    gravar("transferencias-valor-negativo.json", [negativo])

    # Formato visto na execução real de 2026-12-14: João Pessoa, 2022-06, página 2, item 1154903091.
    com_espaco = copy.deepcopy(jp[:2])
    com_espaco[1]["id"] = 1154903091
    com_espaco[1]["valor"] = "- 3.110,00"
    gravar("transferencias-negativo-com-espaco.json", com_espaco)

    pf = copy.deepcopy(base)
    pf["id"] = 900000002
    pf["tipoFavorecido"] = "Pessoa Física"
    pf["favorecido"] = {"codigo": "***.456.789-**", "descricao": "FULANO DE TAL"}
    gravar("transferencias-pessoa-fisica.json", [pf])

    invalido = copy.deepcopy(base)
    invalido["valor"] = "1,2,3"
    gravar("transferencias-valor-invalido.json", [invalido])

    gravar("transferencias-nao-lista.json", {"erro": "x"})

    nbf = ler("beneficio-novo-bolsa-familia-jp-202410.json")
    segunda = copy.deepcopy(nbf[0])
    segunda["id"] = 900000003
    segunda["valor"] = 1000.5
    segunda["quantidadeBeneficiados"] = 10
    gravar("beneficio-duas-linhas.json", [nbf[0], segunda])

    pessoal = copy.deepcopy(nbf[0])
    pessoal.update({"cpf": "***.111.222-**", "nis": "12345678901", "nome": "BELTRANA DE TAL"})
    gravar("beneficio-com-dados-pessoais.json", [pessoal])

    gravar("erro-ecoando-chave-500.json", {"Erro na API": "falha ao validar a chave canario-0123456789abcdef-canario"})

    (AQUI / "pagina-html-503.html").write_text(
        "<html><head><title>503 Service Unavailable</title></head>"
        "<body><h1>503 Service Unavailable</h1></body></html>\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
