"""Conferência manual das orientações guardadas (T035). Usa rede: não roda nos testes.

    uv run python scripts/conferir_orientacoes.py [--gravar]

Busca cada página de `curadoria/orientacoes.json` com o User-Agent identificado e diz se cada linha do trecho ainda
está, literalmente, num bloco de texto da página. Com `--gravar`, atualiza `conferido_em` das orientações achadas.
Uma página que recusa o cliente, demora demais ou responde erro fica registrada como tal: o laboratório não contorna
bloqueios (Constituição IV).
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime
from html.parser import HTMLParser
from zoneinfo import ZoneInfo

import httpx

from normas_transito.fonte_normas import USER_AGENT
from normas_transito.orientacoes import ARQUIVO_ORIENTACOES, dominio_oficial

_BLOCOS = {"p", "li", "h1", "h2", "h3", "h4", "dt", "dd", "td", "th", "summary"}
_IGNORAR = {"script", "style", "nav", "footer", "header", "noscript"}


class _Blocos(HTMLParser):
    """Os blocos de texto da página, com os espaços normalizados."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocos: list[str] = []
        self._atual: list[str] | None = None
        self._ignorar = 0

    def handle_starttag(self, tag, attrs):
        if tag in _IGNORAR:
            self._ignorar += 1
        if tag in _BLOCOS and not self._ignorar:
            self._fechar()
            self._atual = []

    def handle_endtag(self, tag):
        if tag in _IGNORAR and self._ignorar:
            self._ignorar -= 1
        if tag in _BLOCOS:
            self._fechar()

    def handle_data(self, data):
        if self._atual is not None and not self._ignorar:
            self._atual.append(data)

    def _fechar(self) -> None:
        if self._atual is not None:
            texto = " ".join("".join(self._atual).split())
            if texto:
                self.blocos.append(texto)
        self._atual = None


def blocos(html: str) -> list[str]:
    leitor = _Blocos()
    leitor.feed(html)
    leitor.close()
    leitor._fechar()
    return leitor.blocos


def conferir(cliente: httpx.Client, orientacao: dict) -> tuple[bool, str]:
    if not dominio_oficial(orientacao["url"]):
        return False, "endereço fora de domínio oficial"
    inicio = time.monotonic()
    try:
        resposta = cliente.get(orientacao["url"])
    except httpx.TimeoutException:
        return False, "sem resposta no prazo"
    except httpx.HTTPError as erro:
        return False, f"falha de conexão ({type(erro).__name__}); não contornada"
    duracao = time.monotonic() - inicio
    if resposta.status_code != 200:
        return False, f"HTTP {resposta.status_code} em {duracao:.1f} s"
    presentes = set(blocos(resposta.text))
    faltam = [linha for linha in orientacao["trecho"].split("\n") if linha not in presentes]
    if faltam:
        return False, f"{len(faltam)} linha(s) do trecho não estão na página; a primeira: “{faltam[0][:80]}…”"
    return True, f"trecho presente (HTTP 200 em {duracao:.1f} s)"


def main() -> None:
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argumentos.add_argument("--gravar", action="store_true", help="atualizar conferido_em na curadoria")
    opcoes = argumentos.parse_args()

    curadoria = json.loads(ARQUIVO_ORIENTACOES.read_text(encoding="utf-8"))
    hoje = datetime.now(ZoneInfo("America/Sao_Paulo")).date().isoformat()  # data de Brasília, como no serviço
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=60.0, follow_redirects=False) as cliente:
        for orientacao in curadoria["orientacoes"]:
            achou, detalhe = conferir(cliente, orientacao)
            print(f"| {orientacao['orgao']} | {orientacao['titulo']} | {'sim' if achou else 'não'} | {detalhe} |")
            if achou and opcoes.gravar:
                orientacao["conferido_em"] = hoje

    if opcoes.gravar:
        ARQUIVO_ORIENTACOES.write_text(json.dumps(curadoria, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"conferido_em atualizado em {ARQUIVO_ORIENTACOES}")


if __name__ == "__main__":
    main()
