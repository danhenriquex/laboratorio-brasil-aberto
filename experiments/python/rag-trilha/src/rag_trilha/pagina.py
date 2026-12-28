"""A página da trilha: um HTML de leitura gerado do resumo (docs/dados/trilha-rag.json).

Cada número da página sai do resumo; nada é digitado à mão. Os textos que vêm do resumo
(perguntas, hipóteses, vereditos) passam por escape, porque são dados e não marcação.
"""

from __future__ import annotations

import json
from html import escape
from pathlib import Path

ENTRADA = Path("../../../docs/dados/trilha-rag.json")
SAIDA = Path("../../../docs/painel/trilha-rag.html")
GITHUB = "https://github.com/danhenriquex/laboratorio-brasil-aberto/blob/develop/"

TIPOS = {
    "literal": "literal",
    "parafrase": "paráfrase",
    "varias_normas": "várias normas",
    "caso_concreto": "caso concreto",
    "varios_saltos": "vários saltos",
}
POR_TRECHOS = ("R0", "R1")  # medem o recall@30; do R2 em diante, o recall com 2.000 caracteres
EXTENSO = {1: "Um", 2: "Dois", 3: "Três", 4: "Quatro", 5: "Cinco", 6: "Seis", 7: "Sete", 8: "Oito", 9: "Nove", 10: "Dez"}


TECNICAS = {"reescrita": "reescrita da pergunta", "multiplas": "múltiplas consultas", "hyde": "HyDE"}


def _e(texto: object) -> str:
    return escape(str(texto))


def numero(x: float | None, casas: int = 3) -> str:
    return "—" if x is None else f"{x:.{casas}f}".replace(".", ",")


def tempo(ms: float | None) -> str:
    if ms is None:
        return "—"
    if ms >= 1000:
        return f"{ms / 1000:.1f} s".replace(".", ",")
    return f"{ms:.0f} ms" if ms >= 10 else f"{ms:.1f} ms".replace(".", ",")


def dolares(x: float | None) -> str:
    if x is None:
        return "—"
    return "US$ 0" if x == 0 else f"US$ {x:.2f}".replace(".", ",")


def medida(passo: str) -> str:
    return "recall_30" if passo in POR_TRECHOS else "recall_2000"


def descrever(c: dict) -> str:
    """A configuração em uma linha: embedding, divisão, busca, banco e reranker."""
    partes = [c["embedding"].split("/")[-1] if c["embedding"] else "sem embedding"]
    partes.append(f"busca por {c['divisao']}, entrega o {c['entrega']}" if c["entrega"] else f"trecho: {c['divisao']}")
    busca = c["busca"] or {}
    if busca.get("tipo") and busca["tipo"] != "densa":
        k = f", k {busca['k_rrf']}" if busca["tipo"] == "hibrida" and busca.get("k_rrf") else ""
        partes.append(f"busca {busca['tipo'].replace('hibrida', 'híbrida')}{k}")
    if c["banco"]:
        b = c["banco"]
        p = b.get("parametros") or {}
        ef = p.get("ef_search") or (p.get("busca") or {}).get("hnsw_ef")
        partes.append(f"{b['nome']} {b['indice']} {b['precisao']}" + (f", ef {ef}" if ef else ""))
    if c.get("transformacao"):
        t = c["transformacao"]
        nome = TECNICAS.get(t["tecnica"], t["tecnica"])
        versoes = f", {t['versoes']} versões" if t["tecnica"] == "multiplas" else ""
        partes.append(f"{nome}{versoes} ({t['modelo'].split('/')[-1]})")
    if c.get("reranker"):
        r = c["reranker"]
        arq = " (ColBERT)" if r.get("arquitetura") == "colbert" else ""
        lida = " e a pergunta transformada" if r.get("pergunta") == "transformada" else ""
        partes.append(f"rerank {r['modelo'].split('/')[-1]}{arq} lendo o {r['leitura']}{lida}, {r['candidatos']} candidatos")
    return " · ".join(partes)


def detalhe(r: dict) -> str:
    """A linha de apoio de cada rodada, com o que importa no passo dela."""
    t = r["total"]
    mrr = f"MRR {numero(t['mrr'])}"
    p = r["passo"]
    if p == "R1":
        return f"{mrr} · índice {dolares(r['custo_indice_usd'])}" if r["custo_indice_usd"] else f"{mrr} · na máquina"
    if p in ("R2", "R3"):
        return f"4.000 caracteres {numero(t['recall_4000'])} · {mrr}"
    if p == "S1":
        nb = r.get("no_banco_p50_ms")
        return f"busca p50 {tempo(r['busca_p50_ms'])}" + (f" · no banco {tempo(nb)}" if nb else "")
    if r["configuracao"].get("transformacao"):
        custo = (r.get("transformacao_mil_perguntas_usd") or 0) + (r.get("reranker_mil_perguntas_usd") or 0)
        rerank = f" · rerank p50 {tempo(r.get('reranker_p50_ms'))}" if r["configuracao"].get("reranker") else ""
        return f"{mrr} · transformação p50 {tempo(r.get('transformacao_p50_ms'))}{rerank} · {dolares(custo)} por mil perguntas"
    if r["configuracao"].get("reranker"):
        return (
            f"{mrr} · rerank p50 {tempo(r.get('reranker_p50_ms'))}"
            f" · {dolares(r.get('reranker_mil_perguntas_usd'))} por mil perguntas"
        )
    return mrr


def classe_do_veredito(v: str) -> str:
    v = v.lower()
    if v.startswith("confirmou"):
        return "sim"
    if v.startswith(("em parte", "vale para", "a premissa")):
        return "parte"
    return "nao"


def _coluna(pid: str, valor: float, chave: bool) -> str:
    return (
        f'<div class="col{" chave" if chave else ""}"><b>{numero(valor)}</b>'
        f'<i style="height:{valor * 100:.1f}%"></i><span>{_e(pid)}</span></div>'
    )


def _rodadas(rs: list[dict], m: str, tem_partida: bool) -> str:
    ordem = sorted(rs, key=lambda r: (r["papel"] != "ponto de partida", -(r["total"][m] or 0)))
    linhas = []
    for r in ordem:
        v = r["total"][m]
        cls = {"escolhido": "esc", "ponto de partida": "base"}.get(r["papel"], "")
        papel = {"escolhido": "escolhida", "ponto de partida": "ponto de partida"}.get(r["papel"], "")
        if r["papel"] == "escolhido" and not tem_partida:
            papel = "escolhida e ponto de partida"
        linhas.append(
            f'<li class="{cls}"><div class="nm"><strong>{_e(r["configuracao"]["nome"])}</strong>'
            + (f" <em>{_e(papel)}</em>" if papel else "")
            + f'<small>{_e(descrever(r["configuracao"]))}</small></div>'
            f'<div class="bar"><i style="width:{(v or 0) * 100:.1f}%"></i><b>{numero(v)}</b></div>'
            f'<small class="ex">{_e(detalhe(r))}</small></li>'
        )
    return f'<ul class="rods">{"".join(linhas)}</ul>'


def _por_tipo(partida: dict, escolhida: dict, m: str) -> str:
    filas = []
    for chave, rotulo in TIPOS.items():
        a = partida["por_tipo"].get(chave, {}).get(m)
        b = escolhida["por_tipo"].get(chave, {}).get(m)
        if a is None or b is None:
            continue
        q = escolhida["por_tipo"][chave].get("perguntas")
        dif = b - a
        sinal = "up" if dif > 0.0005 else "dn" if dif < -0.0005 else ""
        filas.append(
            f'<li><span>{_e(rotulo)} <small>{_e(q)} perguntas</small></span>'
            f'<div class="dupla"><i class="a" style="width:{a * 100:.1f}%"></i>'
            f'<i class="b" style="width:{b * 100:.1f}%"></i></div>'
            f'<b>{numero(a)} → {numero(b)}</b><small class="d {sinal}">{"+" if dif > 0 else ""}{numero(dif)}</small></li>'
        )
    if not filas:
        return ""
    return f'<h3>Por tipo de pergunta: ponto de partida contra a escolhida</h3><ul class="tipos">{"".join(filas)}</ul>'


def _hipotese(itens: list[dict]) -> str:
    if not itens:
        return '<p class="nota">Este passo não teve hipótese: ele monta o conjunto de avaliação e mede o ponto de partida.</p>'
    linhas = "".join(
        f'<tr><td>{_e(h["item"])}</td><td>{_e(h["numero"])}</td>'
        f'<td><span class="v {classe_do_veredito(h["veredito"])}">{_e(h["veredito"])}</span></td></tr>'
        for h in itens
    )
    return (
        '<h3>A hipótese, item a item</h3><div class="scroll"><table class="stack"><thead><tr>'
        f"<th>O que eu esperava</th><th>O que deu</th><th>Veredito</th></tr></thead><tbody>{linhas}</tbody></table></div>"
    )


def _gate(g: dict | None) -> str:
    """R7: a separação pela maior nota e as recusas do gate, com o intervalo de 95% (bootstrap estratificado)."""
    if not g:
        return ""
    certas, sem = g["recusas_certas"], g["recusas_sem_motivo"]

    def ic(par: list[float]) -> str:
        return f"[{numero(par[0])}, {numero(par[1])}]"

    return (
        "<h3>O gate de abstenção, com o limiar escolhido deixando cada pergunta de fora</h3>"
        '<div class="figs">'
        f"<div><b>{certas['n']} de {certas['de']}</b><span>fora do escopo recusadas {ic(certas['ic95'])}</span></div>"
        f"<div><b>{sem['n']} de {sem['de']}</b><span>recusadas sem motivo {ic(sem['ic95'])}</span></div>"
        f"<div><b>{numero(g['auc'])}</b><span>AUC {numero(g['auc'])} {ic(g['auc_ic95'])}</span></div>"
        "</div>"
        f'<p class="nota">Sem gate, nenhuma é recusada. O limiar {numero(g["limiar_do_produto"])}, escolhido com todas as '
        "perguntas, fica só como registro do valor que iria para o produto; os números acima são da validação cruzada.</p>"
    )


def montar_pagina(resumo: dict) -> str:
    passos = resumo["passos"]
    rodadas = resumo["rodadas"]
    por_passo = {p["id"]: [r for r in rodadas if r["passo"] == p["id"]] for p in passos}
    escolhida = {
        pid: next((r for r in rs if r["papel"] == "escolhido"), rs[0]) for pid, rs in por_passo.items() if rs
    }
    ultimo = passos[-1]["id"]
    atual = escolhida[ultimo]
    m_atual = medida(ultimo)

    escada = [(p["id"], escolhida[p["id"]]["total"][medida(p["id"])], medida(p["id"])) for p in passos]
    cols30 = "".join(_coluna(pid, v, pid == ultimo) for pid, v, m in escada if m == "recall_30" and v is not None)
    cols2k = "".join(_coluna(pid, v, pid == ultimo) for pid, v, m in escada if m == "recall_2000" and v is not None)

    secoes, links = [], []
    for p in passos:
        pid = p["id"]
        rs = por_passo[pid]
        if not rs:
            continue
        m = medida(pid)
        rotulo = "recall@30 dos essenciais" if m == "recall_30" else "recall dos essenciais com 2.000 caracteres entregues"
        partida = next((r for r in rs if r["papel"] == "ponto de partida"), None)
        tipos = ""
        if partida and escolhida[pid] is not partida and pid != "S1":
            tipos = _por_tipo(partida, escolhida[pid], m)
        links.append(f'<a href="#{_e(pid.lower())}">{_e(pid)}</a>')
        secoes.append(
            f'<section class="band passo" id="{_e(pid.lower())}"><div class="in">'
            f'<p class="id">{_e(pid)}</p><h2>{_e(p["titulo"])}</h2>'
            f'<p class="perg">{_e(p["pergunta"])}</p>'
            f'<div class="escolha"><span>Ficou</span><p>{_e(p["escolha"])}</p></div>'
            f"<h3>As rodadas, pelo {_e(rotulo)}</h3>{_rodadas(rs, m, partida is not None)}"
            f"{_gate(p.get('gate'))}{tipos}{_hipotese(p['hipotese'])}"
            f'<p class="fonte">Resultados completos em <a href="{GITHUB}{_e(p["results"])}">{_e(p["results"])}</a></p>'
            "</div></section>"
        )

    quantos = EXTENSO.get(len(passos), str(len(passos)))
    if m_atual == "recall_2000":
        titulo = f"{quantos} passos depois, o recall dos dispositivos essenciais chega a {numero(atual['total']['recall_2000'])} com 2.000 caracteres"
        fig = "recall com 2.000 caracteres"
    else:
        titulo = f"{quantos} passos depois, o recall@30 dos dispositivos essenciais chega a {numero(atual['total']['recall_30'])}"
        fig = "recall@30"
    orc = resumo["orcamento"]
    graficos = []
    if cols30:
        graficos.append(f'<div class="g1"><div class="grp">{cols30}</div><small>recall@30 por dispositivo</small></div>')
    if cols2k:
        graficos.append(
            f'<div class="g2"><div class="grp">{cols2k}</div><small>recall com 2.000 caracteres entregues, medida do R2 em diante</small></div>'
        )

    return (
        '<!DOCTYPE html>\n<html lang="pt-BR"><head><meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        "<title>Trilha de RAG</title>\n"
        '<meta name="claude:search" content="Diário dos experimentos de RAG sobre o Código de Trânsito Brasileiro: '
        "para cada passo, a pergunta, a hipótese item a item com o veredito, as rodadas medidas em barras e a configuração "
        "que ficou. Página de leitura em estilo de jornal, com a evolução do recall dos dispositivos essenciais do ponto de "
        'partida até o passo mais recente.">\n'
        '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
        '<link href="https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,600&family=Inter:wght@400;600&display=swap" rel="stylesheet">\n'
        f"{ESTILO}\n<body>\n"
        '<header class="band"><div class="in top"><div>\n'
        '<span class="tab">Laboratório · trilha de RAG</span>\n'
        f"<h1>{_e(titulo)}</h1>\n"
        f'<p class="lede">Cada passo começa por uma pergunta e por uma hipótese escrita antes de medir. As {_e(atual["total"]["perguntas"])} '
        "perguntas sobre o Código de Trânsito são as mesmas em todas as rodadas, e cada número abaixo vem de uma rodada guardada no laboratório.</p>\n"
        '<div class="figs">'
        f'<div><b class="r">{numero(atual["total"][m_atual])}</b><span>{_e(fig)}, hoje ({_e(ultimo)})</span></div>'
        f'<div><b>{numero(atual["total"]["mrr"])}</b><span>MRR da configuração de hoje</span></div>'
        f"<div><b>{len(rodadas)}</b><span>rodadas em {len(passos)} passos</span></div>"
        f'<div><b>{dolares(orc["gasto_usd"])}</b><span>gastos dos {dolares(orc["teto_usd"])} do orçamento</span></div>'
        "</div></div>\n"
        f'<div class="chart" id="escada"><p>A configuração que ficou em cada passo</p><div class="esc2">{"".join(graficos)}</div></div>\n'
        "</div></header>\n"
        f'<div class="band navb"><nav class="scroll in">{"".join(links)}<a href="#adiante">Adiante</a></nav></div>\n'
        f'{"".join(secoes)}\n'
        '<footer class="band" id="adiante"><div class="in">\n'
        "<h2>Adiante</h2>\n"
        f'<p>A configuração fixa a partir daqui é a escolha do {_e(ultimo)}: {_e(passos[-1]["escolha"])}. '
        f'O próximo passo está em <a href="{GITHUB}docs/trilha-rag.md">docs/trilha-rag.md</a>.</p>\n'
        f'<p class="nota">Gerada de <a href="{GITHUB}docs/dados/trilha-rag.json">docs/dados/trilha-rag.json</a> '
        f'(versão {_e(resumo["versao"])}) pelo comando <code>rag-trilha pagina</code>. O R0 e o R1 medem o recall@30; do R2 em diante, '
        "a medida é o recall com 2.000 caracteres entregues, e o de 4.000 aparece ao lado onde ajudou a decidir.</p>\n"
        "</div></footer>\n</body></html>\n"
    )


def gravar_pagina(entrada: Path, saida: Path) -> dict:
    resumo = json.loads(Path(entrada).read_text(encoding="utf-8"))
    saida = Path(saida)
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(montar_pagina(resumo), encoding="utf-8")
    return resumo


ESTILO = """<style>
:root{color-scheme:light dark;--bg:light-dark(#fff,#10191e);--ink:light-dark(#121212,#e9eef0);--mut:light-dark(#555,#a6b3b9);--red:light-dark(#e3120b,#ff5a4f);--sl:light-dark(#2e6f8e,#7fb9d4);--pan:light-dark(#e3ecf0,#18262d);--rule:light-dark(#d4dde1,#2a3a42)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
html{scroll-padding-top:72px}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 Inter,system-ui,sans-serif;overflow-x:clip}
a{color:var(--sl)}
.band{padding-block:clamp(28px,4vw,64px);padding-left:max(5vw,16px);padding-right:max(5vw,16px)}
.in{max-width:1240px;margin:0 auto}
h1,h2{font-family:"Source Serif 4",Georgia,serif;font-weight:600;line-height:1.05;margin:0}
h1{font-size:clamp(32px,5vw,52px);max-width:20ch}
h2{font-size:clamp(28px,3.6vw,40px);max-width:24ch}
h3{font-size:17px;margin:36px 0 12px}
.tab{display:inline-block;background:var(--red);color:#fff;font-weight:600;padding:4px 12px;margin-bottom:20px}
.lede{font-size:18px;max-width:62ch;color:var(--mut);margin:16px 0 0}
.top{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.1fr);gap:clamp(24px,4vw,56px);align-items:end}
@media(max-width:820px){.top{grid-template-columns:minmax(0,1fr)}}
.figs{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));border-top:2px solid var(--ink);margin-top:28px}
.figs div{padding:12px 16px 12px 0;border-bottom:1px solid var(--rule)}
.figs b{display:block;font:600 clamp(28px,3.4vw,40px)/1.1 "Source Serif 4",Georgia,serif}
.figs b.r{color:var(--red)}
.figs span{font-size:14px;color:var(--mut)}
.chart{background:var(--pan);padding:20px}
.chart p{margin:0 0 4px;font-size:14px;color:var(--mut)}
.esc2{display:grid;grid-template-columns:2fr 4fr;gap:18px}
.grp{display:flex;gap:8px;align-items:stretch;height:240px;border-bottom:2px solid var(--ink);position:relative}
.esc2 small{display:block;font-size:13px;color:var(--mut);margin-top:30px}
.col{flex:1;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;position:relative}
.col i{display:block;width:100%;background:var(--sl)}
.col.chave i{background:var(--red)}
.col b{font-size:14px;margin-bottom:4px}
.col span{position:absolute;bottom:-26px;font-size:13px;font-weight:600}
nav.scroll{display:flex;gap:4px;white-space:nowrap;border-block:1px solid var(--rule);padding-block:6px}
nav a{padding:10px 14px;text-decoration:none;font-weight:600;color:var(--ink);min-height:44px;display:inline-flex;align-items:center}
nav a:hover,nav a:focus-visible{background:var(--pan)}
.passo:nth-of-type(even){background:var(--pan)}
.passo:nth-of-type(even) .rods i,.passo:nth-of-type(even) .tipos .dupla{background-color:var(--bg)}
.id{color:var(--red);font-weight:600;margin:0 0 6px;font-size:15px}
.perg{font-size:18px;max-width:64ch;margin:14px 0 0}
.escolha{display:flex;gap:16px;align-items:baseline;border-top:2px solid var(--ink);margin-top:24px;padding-top:12px;max-width:900px}
.escolha span{font-weight:600;color:var(--red);flex:none}
.escolha p{margin:0;font:600 19px/1.35 "Source Serif 4",Georgia,serif}
.rods,.tipos{list-style:none;margin:0;padding:0}
.rods li{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr);gap:4px 20px;padding:10px 0;border-bottom:1px solid var(--rule)}
@media(max-width:700px){.rods li{grid-template-columns:minmax(0,1fr)}}
.nm strong{font-size:15px}
.nm em{font-style:normal;font-size:13px;font-weight:600;color:var(--sl);margin-left:6px}
.esc .nm em{color:var(--red)}
.nm small{display:block;font-size:13px;color:var(--mut)}
.bar{display:flex;align-items:center;gap:10px}
.bar i{display:block;height:14px;background:var(--sl);background-clip:content-box}
.base .bar i{background:var(--mut)}
.esc .bar i{background:var(--red)}
.bar b{font-variant-numeric:tabular-nums;flex:none}
.ex{grid-column:1/-1;font-size:13px;color:var(--mut)}
@media(min-width:701px){.ex{grid-column:2}}
.tipos li{display:grid;grid-template-columns:minmax(0,10em) minmax(0,1fr) auto 4.5em;gap:12px;align-items:center;padding:6px 0}
@media(max-width:560px){.tipos li{grid-template-columns:minmax(0,1fr) auto 4em}.tipos .dupla{grid-column:1/-1;order:3}}
.tipos span small{display:block;color:var(--mut);font-size:13px}
.dupla{position:relative;height:18px}
.dupla i{position:absolute;left:0;height:8px}
.dupla .a{top:0;background:var(--mut);opacity:.55}
.dupla .b{top:10px;background:var(--red)}
.tipos b{font-variant-numeric:tabular-nums;font-weight:600;font-size:15px}
.d{font-size:13px;font-variant-numeric:tabular-nums;text-align:right}
.d.up{color:var(--sl);font-weight:600}.d.dn{color:var(--red);font-weight:600}
table{border-collapse:collapse;width:100%;font-size:15px}
th{text-align:left;font-size:14px;border-bottom:2px solid var(--ink);padding:8px 12px 8px 0}
td{vertical-align:top;border-bottom:1px solid var(--rule);padding:10px 12px 10px 0}
td:first-child{width:36%}
.v{display:inline-block;font-size:14px;font-weight:600;padding:1px 0}
.v.sim{color:var(--sl)}.v.nao{color:var(--red)}.v.parte{color:var(--mut)}
.nota,.fonte{font-size:14px;color:var(--mut)}
.fonte{margin-top:24px}
.scroll,pre{overflow-x:auto}.scroll a{flex:none}
.navb{padding-block:0}
footer{border-top:2px solid var(--ink)}
footer p{max-width:70ch}
@media(max-width:600px){table{font-size:13px}.stack thead{display:none}.stack tr{display:grid;padding-block:10px;border-bottom:1px solid var(--rule)}.stack td{display:flow-root;border:0;padding:3px 0;padding-inline-start:8em;text-align:start;width:auto}.stack td::before{content:attr(data-l);float:inline-start;width:7.5em;margin-inline-start:-8em;white-space:normal;color:var(--mut)}.stack td:empty{display:none}}
</style><script>new MutationObserver(()=>{for(const c of document.querySelectorAll('.stack td:not([data-l])')){let i=0,p=c;while(p=p.previousElementSibling)i+=p.colSpan;c.dataset.l=c.closest('table').rows[0].cells[i]?.textContent||''}}).observe(document,{childList:true,subtree:true})</script></head>"""
