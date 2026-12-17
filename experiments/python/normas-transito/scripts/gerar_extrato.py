"""Gera o extrato da compilação vigente do CTB usado nas fixtures (tasks T004; research R12). Manual, com rede.

Baixa os metadados do normas.leg.br, acha a versão vigente (`Current`) e baixa o texto pelo caminho público
(`/api/public/binario/{uuid}/texto`; research R3), com o User-Agent identificado do laboratório. Guarda só o
`<body>`: o `<head>` traz as propriedades do documento Word, com o nome de quem o preparou (research R8).

Do corpo, guarda:
- o cabeçalho da lei, até "Faço saber…";
- os capítulos e seções acima de cada artigo escolhido;
- os parágrafos dos artigos escolhidos;
- a linha "Brasília, …" (sem as assinaturas que vêm depois).

Uso: uv run python scripts/gerar_extrato.py [--artigos 1,9,96,...] [--saida tests/fixtures/compilacao-extrato.html]
"""

from __future__ import annotations

import argparse
import hashlib
import html
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

import httpx

URL_BASE = "https://normas.leg.br/api/public"
URN = "urn:lex:br:federal:lei:1997-09-23;9503"
USER_AGENT = "laboratorio-brasil-aberto/0.1"
ARTIGOS = "1,9,40,46,96,124,160,176,177,178,187,277,279,301,302,303,304,305,312,312-A,340"
PADRAO_SAIDA = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "compilacao-extrato.html"

_PARAGRAFO = re.compile(r"<(p|h\d)(?:\s[^>]*)?>.*?</\1>", re.S)
_ARTIGO = re.compile(r"^Art\. (\d+)(?:º|o)?(-[A-Z])?")
_TITULO = re.compile(r"^(CAPÍTULO|Seção|Subseção|TÍTULO)\b")


def texto(paragrafo: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", paragrafo)).replace("\xa0", " ")).strip()


def baixar() -> tuple[bytes, str]:
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=60) as cliente:
        meta = cliente.get(f"{URL_BASE}/normas", params={"urn": URN, "tipo_documento": "maior-detalhe"})
        meta.raise_for_status()
        vigente = next(e for e in meta.json()["encoding"] if e.get("version") == "Current")
        uuid = vigente["contentUrl"].rstrip("/").split("/")[-2]
        url = f"{URL_BASE}/binario/{uuid}/texto"
        r = cliente.get(url)
        r.raise_for_status()
        return r.content, url


def extrair(bruto: bytes, artigos: set[str]) -> str:
    documento = bruto.decode("utf-8")
    corpo = documento[documento.index("<body") :]
    paragrafos = [m.group(0) for m in _PARAGRAFO.finditer(corpo)]
    saida: list[str] = []
    capitulo: list[str] = []  # "CAPÍTULO X" e o nome (parágrafos crus)
    secao: list[str] = []  # "Seção I" e o nome
    emitidos: list[str] = []
    bloco: list[str] | None = None  # o bloco de título que está recebendo o nome
    no_cabecalho, dentro = True, False
    for p in paragrafos:
        t = texto(p)
        if no_cabecalho:
            saida.append(p)
            no_cabecalho = not t.startswith("Faço saber")
            continue
        if t.startswith("Brasília,"):
            saida.append(p)
            break
        if _TITULO.match(t):
            if t.startswith(("CAPÍTULO", "TÍTULO")):
                capitulo, secao = [p], []
                bloco = capitulo
            else:
                secao = [p]
                bloco = secao
            dentro = False
            continue
        m = _ARTIGO.match(t)
        if bloco is not None and t and not m:
            bloco.append(p)  # o nome do capítulo ou da seção, ou a anotação do capítulo
            continue
        bloco = None
        if m:
            dentro = (m.group(1) + (m.group(2) or "")) in artigos
            if dentro and capitulo + secao != emitidos:
                saida.extend(capitulo + secao)
                emitidos = capitulo + secao
        if dentro and t:
            saida.append(p)
    return (
        '<html><head><meta http-equiv="Content-Type" content="text/html; charset=UTF-8" />'
        "<title>extrato</title></head><body>\n" + "\n".join(saida) + "\n</body></html>\n"
    )


def main() -> int:
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argumentos.add_argument("--artigos", default=ARTIGOS)
    argumentos.add_argument("--saida", type=Path, default=PADRAO_SAIDA)
    a = argumentos.parse_args()
    bruto, url = baixar()
    extrato = extrair(bruto, set(a.artigos.split(",")))
    for proibido in ("DocumentProperties", "o:Author", "o:LastAuthor"):
        if proibido in extrato:
            print(f"o extrato contém {proibido}: abortado", file=sys.stderr)
            return 1
    a.saida.write_text(extrato, encoding="utf-8")
    print(f"{datetime.now(UTC):%Y-%m-%dT%H:%M:%SZ} {url}")
    print(f"bruto: {len(bruto)} bytes, sha256 {hashlib.sha256(bruto).hexdigest()}")
    print(f"extrato: {a.saida} ({len(extrato)} caracteres)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
