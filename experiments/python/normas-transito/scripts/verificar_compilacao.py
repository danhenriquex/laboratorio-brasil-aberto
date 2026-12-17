"""Verificação manual contra a fonte real (T027; SC-001, FR-012). Usa rede: não roda nos testes.

    uv run python scripts/verificar_compilacao.py [--html dados/copias/ctb-compilacao.html]

Baixa a compilação vigente do normas.leg.br (User-Agent identificado), lê com `minimo_artigos=341` e grava
`specs/012-normas-transito/verificacao-real-AAAA-MM-DD.md` com as contagens, as anotações `outro`, os parágrafos
ignorados e a tabela de 30 dispositivos para a conferência do SC-001. O HTML baixado fica em `dados/` (fora do git):
o `<head>` dele tem propriedades do documento que nunca são lidas nem versionadas (research R8).
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import re
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from normas_transito.config import Configuracao
import httpx

from normas_transito.fonte_normas import USER_AGENT, ClienteNormas
from normas_transito.leitura import Compilacao, No, ler_compilacao, romano

PROJETO = Path(__file__).resolve().parents[1]
RAIZ = PROJETO.parents[2]
SPECS = RAIZ / "specs" / "012-normas-transito"
URL_SENADO = "https://legis.senado.leg.br/dadosabertos/legislacao/551379.json"
_NUMERO_SENADO = re.compile(r"nº\s*([\d.]+)")


async def baixar() -> tuple[bytes, str, str]:
    cliente = ClienteNormas(Configuracao(prazo_fonte_s=60.0))
    try:
        versao = await cliente.versao_vigente()
        return await cliente.baixar(versao.url_texto), versao.uuid, versao.url_texto
    finally:
        await cliente.fechar()


def _espalhados(nos: list[No], quantos: int) -> list[No]:
    if len(nos) <= quantos:
        return nos
    passo = len(nos) / quantos
    return [nos[int(i * passo)] for i in range(quantos)]


def escolher(compilacao: Compilacao) -> list[tuple[str, No]]:
    nos = [n for n in compilacao.indice.values() if n.nivel != "artigo"]
    alterados = [n for n in nos if n.estado == "em_vigor" and n.alteracoes]
    sem_vigor = [n for n in nos if n.estado != "em_vigor"]
    com_letra = [a.filhos[0] for a in compilacao.artigos if "-" in a.id]
    originais = [n for n in nos if n.estado == "em_vigor" and not n.alteracoes and n.nivel == "caput"]
    escolha: list[tuple[str, No]] = []
    vistos: set[str] = set()
    for grupo, lista, quantos in (
        ("alterado", alterados, 12),
        ("revogado ou vetado", sem_vigor, 8),
        ("artigo com letra", com_letra, 5),
        ("sem alteração anotada", originais, 5),
    ):
        for no in _espalhados([n for n in lista if n.id not in vistos], quantos):
            vistos.add(no.id)
            escolha.append((grupo, no))
    return escolha


def baixar_senado() -> dict:
    resposta = httpx.get(URL_SENADO, headers={"User-Agent": USER_AGENT}, timeout=60.0)
    resposta.raise_for_status()
    return resposta.json()


def disps_do_senado(dados: dict) -> dict[str, set[str]]:
    """{"Art. 302, § 1, Inciso 3": {"12.971", …}}: normas que o Senado associa a cada dispositivo."""
    documento = dados["DetalheDocumento"]["documentos"]["documento"][0]
    resultado: dict[str, set[str]] = {}
    for disp in documento["disps"]["disp"]:
        nome = disp["nomeDispositivo"].split(" [")[0].strip()
        refs = (disp.get("refs") or {}).get("ref") or []
        refs = refs if isinstance(refs, list) else [refs]
        numeros = {m.group(1).rstrip(".") for r in refs if (m := _NUMERO_SENADO.search(r.get("dispositivo", "")))}
        resultado.setdefault(nome, set()).update(numeros)
    return resultado


def nome_senado(no: No) -> list[str]:
    """O caminho do dispositivo no formato do Senado, do artigo até ele: ["Art. 302", "Art. 302, § 1", …]."""
    partes, atual = [], no
    while atual is not None:
        partes.append(atual)
        atual = atual.pai
    nomes, nome = [], ""
    for parte in reversed(partes):
        fonte = parte.rotulo_fonte
        if parte.nivel == "artigo":
            achado = re.match(r"Art\.\s*(\d+)\s*[º°]?(?:-([A-Z]))?", fonte)
            nome = f"Art. {achado.group(1)}" + (f"-{achado.group(2)}" if achado.group(2) else "")
        elif parte.nivel == "caput":
            nome += ", caput"
        elif parte.nivel == "paragrafo":
            achado = re.match(r"§\s*(\d+)\s*[º°]?(?:-([A-Z]))?", fonte)
            nome += ", Parágrafo Único" if not achado else f", § {achado.group(1)}" + (
                f"-{achado.group(2)}" if achado.group(2) else ""
            )
        elif parte.nivel == "inciso":
            achado = re.match(r"([IVXLC]+)(?:-([A-Z]))?", fonte)
            nome += f", Inciso {romano(achado.group(1))}" + (f"-{achado.group(2)}" if achado.group(2) else "")
        elif parte.nivel == "alinea":
            nome += f", Alínea {fonte[0]}"
        else:
            break
        nomes.append(nome)
    return nomes


def conferir(no: No, senado: dict[str, set[str]]) -> str:
    alteracoes = (no.pai.alteracoes if no.nivel == "caput" and no.pai else []) + no.alteracoes
    nossas = {a.norma.numero for a in alteracoes if a.norma}
    caminho = nome_senado(no)
    proprio = senado.get(caminho[-1], set()) | senado.get(caminho[-1] + ", apenas o Caput", set())
    acima = set().union(*(senado.get(n, set()) for n in caminho[:-1]))
    artigo = set().union(*(v for k, v in senado.items() if k == caminho[0] or k.startswith(caminho[0] + ",")))
    if not nossas:
        return "sem norma a conferir" + (f"; Senado no dispositivo: {', '.join(sorted(proprio))}" if proprio else "")
    situacoes = []
    for numero in sorted(nossas):
        if numero in proprio:
            situacoes.append(f"{numero}: no dispositivo")
        elif numero in acima:
            situacoes.append(f"{numero}: num ancestral")
        elif numero in artigo:
            situacoes.append(f"{numero}: noutro ponto do artigo")
        else:
            situacoes.append(f"{numero}: **não consta**")
    so_senado = proprio - nossas
    if so_senado:
        situacoes.append("só no Senado: " + ", ".join(sorted(so_senado)))
    return "; ".join(situacoes)


def _celula(texto: str | None, limite: int = 140) -> str:
    if texto is None:
        return "—"
    texto = texto.replace("|", "\\|")
    return texto if len(texto) <= limite else texto[: limite - 1] + "…"


def _alteracoes(no: No) -> str:
    alteracoes = (no.pai.alteracoes if no.nivel == "caput" and no.pai else []) + no.alteracoes
    if not alteracoes:
        return "—"
    partes = []
    for a in alteracoes:
        norma = f"{a.norma.tipo} nº {a.norma.numero}/{a.norma.data.year}" if a.norma else "sem norma"
        partes.append(f"{a.tipo} ({norma})")
    return "; ".join(partes)


def relatorio(
    compilacao: Compilacao, conteudo: bytes, uuid: str, url: str, segundos: float, senado: dict[str, set[str]]
) -> str:
    hoje = datetime.now(UTC).date().isoformat()
    niveis = Counter(n.nivel for n in compilacao.indice.values())
    estados = Counter(n.estado for n in compilacao.indice.values() if n.nivel != "artigo")
    outros = [
        (n.rotulo, a.anotacao_original)
        for n in compilacao.indice.values()
        for a in n.alteracoes
        if a.tipo == "outro"
    ]
    linhas = [
        f"# Verificação real da leitura da compilação ({hoje})",
        "",
        "Gerado por `experiments/python/normas-transito/scripts/verificar_compilacao.py` (T027).",
        "",
        "## Fonte",
        "",
        f"- Texto: {url}",
        f"- Versão (UUID): `{uuid}`",
        f"- Tamanho: {len(conteudo):,} bytes; sha256 `{hashlib.sha256(conteudo).hexdigest()}`".replace(",", "."),
        f"- Coletado em: {datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')}",
        f"- Tempo de leitura (montagem da árvore): {segundos:.2f} s",
        "",
        "## Contagens",
        "",
        f"- Artigos: {len(compilacao.artigos)}",
        f"- Dispositivos: {len(compilacao.indice)} ("
        + ", ".join(f"{k}: {v}" for k, v in sorted(niveis.items()))
        + ")",
        "- Estados (sem o nível artigo): " + ", ".join(f"{k}: {v}" for k, v in sorted(estados.items())),
        "- Alterações por tipo: " + ", ".join(f"{k}: {v}" for k, v in compilacao.contagem.items()),
        "",
        f"## Anotações fora da gramática (`outro`): {len(outros)}",
        "",
        *([f"- {r}: “{t}”" for r, t in outros] or ["Nenhuma."]),
        "",
        f"## Parágrafos sem rótulo ignorados dentro dos artigos: {len(compilacao.ignorados)}",
        "",
        *([f"- {_celula(t, 200)}" for t in compilacao.ignorados] or ["Nenhum."]),
        "",
        "## Tabela do SC-001 (30 dispositivos)",
        "",
        "A última coluna cruza as normas de cada alteração com a lista por dispositivo do Senado",
        f"({URL_SENADO}, campo `disps`): no próprio dispositivo, num ancestral, noutro ponto do artigo, ou não consta.",
        "",
        "| # | Grupo | Dispositivo | Estado | Texto do serviço | Alterações do serviço | Senado |",
        "|---|---|---|---|---|---|---|",
    ]
    for i, (grupo, no) in enumerate(escolher(compilacao), 1):
        linhas.append(
            f"| {i} | {grupo} | {no.rotulo} (`{no.id}`) | {no.estado} | {_celula(no.texto)} | {_alteracoes(no)} "
            f"| {conferir(no, senado)} |"
        )
    linhas += ["", "## Conferência", "", "A preencher depois da execução.", ""]
    return "\n".join(linhas)


def main() -> None:
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argumentos.add_argument("--html", type=Path, help="usar um HTML já baixado em vez de baixar")
    opcoes = argumentos.parse_args()

    if opcoes.html:
        conteudo, uuid, url = opcoes.html.read_bytes(), "(arquivo local)", str(opcoes.html)
    else:
        conteudo, uuid, url = asyncio.run(baixar())
        destino = PROJETO / "dados" / "verificacao" / f"ctb-compilacao-{uuid}.html"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(conteudo)

    inicio = time.monotonic()
    compilacao = ler_compilacao(conteudo, minimo_artigos=341)
    segundos = time.monotonic() - inicio

    saida = SPECS / f"verificacao-real-{datetime.now(UTC).date().isoformat()}.md"
    senado = disps_do_senado(baixar_senado())
    saida.write_text(relatorio(compilacao, conteudo, uuid, url, segundos, senado), encoding="utf-8")
    print(f"artigos: {len(compilacao.artigos)}; dispositivos: {len(compilacao.indice)}; leitura: {segundos:.2f} s")
    print(f"alterações: {dict(compilacao.contagem)}; ignorados: {len(compilacao.ignorados)}")
    print(f"relatório: {saida}")


if __name__ == "__main__":
    main()
