"""Leitura da compilação vigente em árvore de dispositivos (research R4, R7; data-model "Dispositivo"; FR-012).

- Só o `<body>` é lido: as propriedades do documento no `<head>` nunca entram na árvore (research R8).
- Cada `<p>` (ou `<hN>`) é um parágrafo. As anotações (parênteses que abrem dentro de um link, ou "(VETADO)") saem
  do texto e viram alterações; parênteses do texto da lei ficam.
- A anotação vai para o dispositivo que ela nomeia pela primeira palavra ("Artigo", "Caput", "Parágrafo",
  "Inciso", "Alínea", "Item"); as demais ficam no dispositivo da própria linha.
- O texto é o da fonte: só os espaços são normalizados.
- Estrutura que não segue as regras levanta `ErroLeitura`, e nada da leitura é usado.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from html.parser import HTMLParser

from normas_transito.anotacoes import TIPOS, Alteracao, ler_anotacao
from normas_transito.erros import ErroLeitura

_BLOCOS = {"p", "h1", "h2", "h3", "h4", "h5", "h6"}
_ROMANOS = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}

_ARTIGO = re.compile(r"^Art\.\s*(\d+)\s*[º°o]?(?:\s*-\s*([A-Z]))?\s*\.?(?=\s|$)\s*")
_PARAGRAFO_UNICO = re.compile(r"^Parágrafo único\s*[.\-–]?\s*")
_PARAGRAFO = re.compile(r"^§\s*(\d+)\s*[º°o]?(?:\s*-\s*([A-Z]))?\s*\.?(?=\s|$)\s*")
_SANCAO = re.compile(r"^(Infração|Penalidade|Medida (?i:administrativa)|Penas?)\b\s*(?:[-–—](?=\s|$)\s*)?")
_INCISO = re.compile(r"^([IVXLC]+)(?:-([A-Z]))?\s*[-–—](?=\s|$)\s*")
_ALINEA = re.compile(r"^([a-z])(?:-([A-Z]))?\)\s*")
_ITEM = re.compile(r"^(\d+)\s*(?:[-–—]|\.)(?=\s|$)\s*")
_TITULO = re.compile(
    r"^(TÍTULO|CAPÍTULO|SEÇÃO|Seção|SUBSEÇÃO|Subseção)\s+([IVXLC]+(?:-[A-Z])?|ÚNIC[OA]|Únic[oa])\.?$"
)
_NIVEL_TITULO = {"TÍTULO": 0, "CAPÍTULO": 1, "SEÇÃO": 2, "SUBSEÇÃO": 3}
_FIM = re.compile(r"^Brasília,")
# "I - (VETADO); e": sem a anotação, sobra só pontuação e conectivo, que não são texto (art. 148-A, § 5º, I)
_SO_PONTUACAO = re.compile(r"[\s;:.,]*(?:e|ou)?[\s;:.,]*")
_ANOTACAO_SEM_LINK = re.compile(r"^\s*(VETAD|Vetad|REVOGAD|Revogad)")


def romano(texto: str) -> int:
    total = 0
    for i, letra in enumerate(texto):
        valor = _ROMANOS[letra]
        proximo = _ROMANOS[texto[i + 1]] if i + 1 < len(texto) else 0
        total += -valor if valor < proximo else valor
    return total


def ordinal(numero: int) -> str:
    return f"{numero}º" if numero < 10 else str(numero)


def _letra(letra: str | None) -> str:
    return f"-{ord(letra) - ord('A') + 1}" if letra else ""


def _com_letra(letra: str | None) -> str:
    return f"-{letra}" if letra else ""


# Partes do id LexML e do rótulo por extenso, usadas também pelo endereçamento (dispositivos.py)
def parte_artigo(numero: int, letra: str | None) -> tuple[str, str]:
    return f"art{numero}{_letra(letra)}", f"art. {ordinal(numero)}{_com_letra(letra)}"


def parte_paragrafo(numero: int | None, letra: str | None) -> tuple[str, str]:
    if numero is None:  # parágrafo único
        return "par1", "parágrafo único"
    return f"par{numero}{_letra(letra)}", f"§ {ordinal(numero)}{_com_letra(letra)}"


def parte_inciso(texto_romano: str, letra: str | None) -> tuple[str, str]:
    return f"inc{romano(texto_romano)}{_letra(letra)}", f"inciso {texto_romano}{_com_letra(letra)}"


def parte_alinea(letra_alinea: str, letra: str | None) -> tuple[str, str]:
    return f"ali{ord(letra_alinea) - ord('a') + 1}{_letra(letra)}", f"alínea {letra_alinea}{_com_letra(letra)}"


def parte_item(numero: int) -> tuple[str, str]:
    return f"ite{numero}", f"item {numero}"


@dataclass(eq=False)
class No:
    id: str
    nivel: str
    rotulo: str
    rotulo_fonte: str
    texto: str | None
    contexto: list[str]
    pai: No | None = None
    estado: str = "em_vigor"
    alteracoes: list[Alteracao] = field(default_factory=list)
    filhos: list[No] = field(default_factory=list)

    def __repr__(self) -> str:
        return f"No({self.id!r})"

    @property
    def base_rotulo(self) -> str:
        """O rótulo que os filhos continuam: o caput não aparece no rótulo dos incisos dele."""
        return self.pai.rotulo if self.nivel == "caput" and self.pai else self.rotulo


@dataclass
class Compilacao:
    indice: dict[str, No]
    artigos: list[No]
    contagem: Counter
    ignorados: list[str]


class _Paragrafos(HTMLParser):
    """Junta o `<body>` em parágrafos: listas de (texto, id do link, endereço)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.no_body = False
        self.paragrafos: list[list[tuple[str, int | None, str | None]]] = []
        self._atual: list | None = None
        self._link: tuple[int, str | None] | None = None
        self._links = 0

    def handle_starttag(self, tag, attrs):
        if tag == "body":
            self.no_body = True
        elif not self.no_body:
            return
        elif tag in _BLOCOS:
            self._atual = []
        elif tag == "a":
            self._links += 1
            self._link = (self._links, dict(attrs).get("href"))
        elif tag == "br" and self._atual is not None:
            self._atual.append((" ", None, None))

    def handle_endtag(self, tag):
        if tag in _BLOCOS and self._atual is not None:
            self.paragrafos.append(self._atual)
            self._atual = None
        elif tag == "a":
            self._link = None
        elif tag == "body":
            self.no_body = False

    def handle_data(self, data):
        if self.no_body and self._atual is not None:
            link_id, href = self._link or (None, None)
            self._atual.append((data, link_id, href))


def _fechamento(texto: str, inicio: int) -> int:
    profundidade = 0
    for i in range(inicio, len(texto)):
        if texto[i] == "(":
            profundidade += 1
        elif texto[i] == ")":
            profundidade -= 1
            if profundidade == 0:
                return i
    return len(texto)


def _separar(pedacos) -> tuple[str, list[tuple[str, list[tuple[str, str | None]]]]]:
    """Separa o texto da lei das anotações: (texto, [(conteúdo da anotação, links)])."""
    texto = "".join(p[0] for p in pedacos)
    dono: list[int | None] = []
    links: dict[int, list] = {}
    for pedaco, link_id, href in pedacos:
        dono.extend([link_id] * len(pedaco))
        if link_id is not None:
            links.setdefault(link_id, ["", href])[0] += pedaco

    saida, anotacoes, i = [], [], 0
    while i < len(texto):
        if texto[i] == "(":
            fim = _fechamento(texto, i)
            conteudo = texto[i + 1 : fim]
            if dono[i] is not None or _ANOTACAO_SEM_LINK.match(conteudo):
                ids = list(dict.fromkeys(d for d in dono[i : fim + 1] if d is not None))
                anotacoes.append((conteudo, [(" ".join(links[d][0].split()), links[d][1]) for d in ids]))
                i = fim + 1
                continue
        saida.append(texto[i])
        i += 1
    return " ".join("".join(saida).split()), anotacoes


class _Montagem:
    def __init__(self) -> None:
        self.indice: dict[str, No] = {}
        self.artigos: list[No] = []
        self.ignorados: list[str] = []
        self.contexto: list[tuple[int, str]] = []
        self.titulo_pendente: int | None = None  # posição em self.contexto do título sem nome ainda
        self.artigo: No | None = None
        self.caput: No | None = None
        self.paragrafo: No | None = None
        self.inciso: No | None = None
        self.alinea: No | None = None
        self.item: No | None = None
        self._ultima_chave: tuple[int, str] | None = None

    # --- estrutura -------------------------------------------------------------------------------------------
    def _novo(self, pai: No | None, parte: tuple[str, str], nivel: str, rotulo_fonte: str, texto: str) -> No:
        id_parte, rotulo_parte = parte
        if pai is None:
            id_, rotulo = id_parte, rotulo_parte
        else:
            id_, rotulo = f"{pai.id}_{id_parte}", f"{pai.base_rotulo}, {rotulo_parte}"
        if id_ in self.indice:
            raise ErroLeitura(f"a compilação tem o dispositivo {rotulo} repetido")
        contexto = self.artigo.contexto if self.artigo and pai is not None else [t for _, t in self.contexto]
        if texto and _SO_PONTUACAO.fullmatch(texto):
            texto = ""
        no = No(id_, nivel, rotulo, rotulo_fonte, texto or None, contexto, pai)
        if pai is not None:
            pai.filhos.append(no)
        self.indice[id_] = no
        return no

    def _exigir(self, no: No | None, nivel: str, rotulo_fonte: str) -> No:
        if no is None:
            onde = f", depois do {self.artigo.rotulo}" if self.artigo else ""
            raise ErroLeitura(f"a compilação tem {nivel} ({rotulo_fonte}) sem o nível acima{onde}")
        return no

    def titulo(self, tipo: str, numero: str) -> None:
        nivel = _NIVEL_TITULO[tipo.upper()]
        self.contexto = [c for c in self.contexto if c[0] < nivel] + [(nivel, f"{tipo} {numero}")]
        self.titulo_pendente = len(self.contexto) - 1
        self.artigo = self.caput = self.paragrafo = self.inciso = self.alinea = self.item = None

    def nome_do_titulo(self, nome: str) -> None:
        nivel, rotulo = self.contexto[self.titulo_pendente]
        self.contexto[self.titulo_pendente] = (nivel, f"{rotulo} — {nome}")
        self.titulo_pendente = None

    def artigo_novo(self, achado: re.Match, texto: str) -> No:
        numero, letra = int(achado.group(1)), achado.group(2)
        chave = (numero, letra or "")
        if self._ultima_chave is not None and chave <= self._ultima_chave:
            raise ErroLeitura(f"a compilação tem o art. {achado.group(0).strip()} fora de ordem")
        self._ultima_chave = chave
        self.titulo_pendente = None
        self.artigo = None
        artigo = self._novo(None, parte_artigo(numero, letra), "artigo", achado.group(0).strip(), "")
        self.artigo = artigo
        self.artigos.append(artigo)
        self.caput = self._novo(artigo, ("cpt", "caput"), "caput", "", texto)
        self.paragrafo = self.inciso = self.alinea = self.item = None
        return self.caput

    def linha(self, texto_completo: str) -> No | None:
        """Classifica um parágrafo dentro de um artigo; devolve o nó criado, ou None se não tem rótulo."""
        if achado := _PARAGRAFO_UNICO.match(texto_completo):
            artigo = self._exigir(self.artigo, "parágrafo", achado.group(0).strip())
            parte, fonte = parte_paragrafo(None, None), achado.group(0).strip()
        elif achado := _PARAGRAFO.match(texto_completo):
            artigo = self._exigir(self.artigo, "parágrafo", achado.group(0).strip())
            parte, fonte = parte_paragrafo(int(achado.group(1)), achado.group(2)), achado.group(0).strip()
        else:
            artigo = None
        if artigo is not None:
            self.paragrafo = self._novo(artigo, parte, "paragrafo", fonte, texto_completo[achado.end() :])
            self.inciso = self.alinea = self.item = None
            return self.paragrafo

        if achado := _SANCAO.match(texto_completo):
            fonte = achado.group(0).strip()
            pai = self.paragrafo or self._exigir(self.artigo, "sanção", fonte)
            ordem = sum(1 for f in pai.filhos if f.nivel == "sancao") + 1
            rotulo = fonte.rstrip(" -–—").lower()
            return self._novo(pai, (f"dpg{ordem}", rotulo), "sancao", fonte, texto_completo[achado.end() :])
        if achado := _INCISO.match(texto_completo):
            fonte = achado.group(0).strip()
            pai = self.paragrafo or self._exigir(self.caput, "inciso", fonte)
            self.inciso = self._novo(
                pai, parte_inciso(achado.group(1), achado.group(2)), "inciso", fonte, texto_completo[achado.end() :]
            )
            self.alinea = self.item = None
            return self.inciso
        if achado := _ALINEA.match(texto_completo):
            fonte = achado.group(0).strip()
            pai = self._exigir(self.inciso or self.paragrafo, "alínea", fonte)  # art. 244, § 1º: alínea sem inciso
            self.alinea = self._novo(
                pai, parte_alinea(achado.group(1), achado.group(2)), "alinea", fonte, texto_completo[achado.end() :]
            )
            self.item = None
            return self.alinea
        if achado := _ITEM.match(texto_completo):
            fonte = achado.group(0).strip()
            pai = self._exigir(self.alinea, "item", fonte)
            self.item = self._novo(pai, parte_item(int(achado.group(1))), "item", fonte, texto_completo[achado.end() :])
            return self.item
        return None

    # --- anotações -------------------------------------------------------------------------------------------
    def destino(self, conteudo: str, proprio: No) -> No:
        primeira = conteudo.lstrip("“”\"' ").split(" ", 1)[0].strip("“”\"'").lower()
        alvo = {
            "artigo": self.artigo,
            "caput": self.caput,
            "parágrafo": self.paragrafo,
            "inciso": self.inciso,
            "alínea": self.alinea,
            "item": self.item,
        }.get(primeira)
        return alvo or proprio


def _estado(texto: str | None, alteracoes: list[Alteracao]) -> str:
    if texto:
        return "em_vigor"
    for alteracao in reversed(alteracoes):
        if alteracao.tipo in ("revogado", "vetado"):
            return alteracao.tipo
    return "em_vigor"


def _definir_estados(artigos: list[No]) -> None:
    def visitar(no: No) -> None:
        for filho in no.filhos:
            if filho.nivel == "caput":
                filho.estado = _estado(filho.texto, filho.alteracoes + no.alteracoes)
            else:
                filho.estado = _estado(filho.texto, filho.alteracoes)
            visitar(filho)

    for artigo in artigos:
        visitar(artigo)
        caput = artigo.filhos[0]
        if caput.estado != "em_vigor" and all(f.estado != "em_vigor" for f in artigo.filhos):
            artigo.estado = caput.estado


def ler_compilacao(html: str | bytes, minimo_artigos: int = 0) -> Compilacao:
    if isinstance(html, bytes):
        try:
            html = html.decode("utf-8")
        except UnicodeDecodeError as erro:
            raise ErroLeitura("a compilação não está em UTF-8") from erro
    leitor = _Paragrafos()
    leitor.feed(html)
    leitor.close()

    montagem = _Montagem()
    inicio = False
    for pedacos in leitor.paragrafos:
        texto, anotacoes = _separar(pedacos)
        if not texto and not anotacoes:
            continue
        if _FIM.match(texto):
            break
        if achado := _TITULO.match(texto):
            inicio = True
            montagem.titulo(achado.group(1), achado.group(2))
            continue
        if achado := _ARTIGO.match(texto):
            inicio = True
            no = montagem.artigo_novo(achado, texto[achado.end() :])
        elif not inicio:
            continue  # cabeçalho e preâmbulo
        else:
            no = montagem.linha(texto)
            if no is None:
                if montagem.titulo_pendente is not None and texto:
                    montagem.nome_do_titulo(texto)
                elif texto:
                    montagem.ignorados.append(texto)
                continue  # anotações de capítulo ou de seção não são de um dispositivo
        for conteudo, links in anotacoes:
            montagem.destino(conteudo, no).alteracoes.extend(ler_anotacao(conteudo, links))

    if len(montagem.artigos) < minimo_artigos:
        raise ErroLeitura(
            f"a compilação tem {len(montagem.artigos)} artigos, menos que o mínimo de {minimo_artigos} artigos"
        )
    _definir_estados(montagem.artigos)
    contagem = Counter({tipo: 0 for tipo in TIPOS})
    for no in montagem.indice.values():
        contagem.update(a.tipo for a in no.alteracoes)
    return Compilacao(montagem.indice, montagem.artigos, contagem, montagem.ignorados)
