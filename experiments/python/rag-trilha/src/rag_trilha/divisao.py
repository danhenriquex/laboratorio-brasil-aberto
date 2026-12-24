"""A divisão do corpus em trechos (research R1 e R2 do R2).

O corpus devolve dispositivos; a divisão os transforma nos trechos que viram vetor. Cada trecho sabe quais
dispositivos cobre, inteiros ou em parte, porque as métricas contam os dispositivos (research R3).

Regras:
- `dispositivo`: um trecho por dispositivo com texto, o R0 e o R1;
- `artigo`: os dispositivos de um artigo, na ordem, separados por quebra de linha, a partir do caput ("Art. N.");
- `tamanho_fixo`: janelas de `palavras` palavras com `sobreposicao` de sobreposição sobre o texto corrido do corpus,
  sem olhar a estrutura. Palavras, e não tokens, porque o tokenizador do Gemini não roda local (research R2).
- `semantica` (opcional): dispositivos vizinhos juntos, cortando nas `trechos − 1` fronteiras de menor semelhança
  entre os vetores vizinhos do índice por dispositivo; o corte não custa nada, porque os vetores já existem.

A entrega por artigo (`{divisao: dispositivo, entrega: artigo}`) não é uma divisão: a busca usa o índice por
dispositivo e a rodada entrega o artigo de cada achado ("busca no pequeno, entrega o grande").

O texto do trecho é o da compilação, sem reescrita; só o espaço entre palavras é normalizado no tamanho fixo.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

import numpy as np

from rag_trilha.corpus import Corpus, Dispositivo

REGRAS = ("dispositivo", "artigo", "tamanho_fixo", "semantica")
ENTREGAS = ("artigo",)
PARAMETROS = {"dispositivo": (), "artigo": (), "tamanho_fixo": ("palavras", "sobreposicao"), "semantica": ("trechos",)}


class ErroDivisao(Exception):
    def __init__(self, mensagem: str, saida: int = 2) -> None:
        super().__init__(mensagem)
        self.saida = saida


@dataclass(frozen=True)
class Cobertura:
    id: str
    inteiro: bool


@dataclass(frozen=True)
class Trecho:
    id: str
    texto: str
    ordem: int
    cobre: tuple[Cobertura, ...]

    @property
    def dispositivos(self) -> list[str]:
        return [c.id for c in self.cobre]


@dataclass(frozen=True)
class Divisao:
    regra: str
    parametros: tuple[tuple[str, int], ...] = field(default=())
    entrega: str | None = None

    @property
    def nome(self) -> str:
        """O nome do índice: a entrega não muda o índice, só o que a rodada entrega."""
        return "-".join([self.regra, *(str(valor) for _, valor in self.parametros)])

    @property
    def rotulo(self) -> str:
        return self.nome if self.entrega is None else f"{self.nome}, entrega {self.entrega}"

    def parametro(self, nome: str) -> int:
        return dict(self.parametros)[nome]

    def como_dict(self) -> dict:
        return {"nome": self.nome, "regra": self.regra, "parametros": dict(self.parametros)}

    def dividir(self, corpus: Corpus, vetores: Mapping[str, np.ndarray] | None = None) -> list[Trecho]:
        """Os trechos; a `semantica` precisa dos vetores do índice por dispositivo (id → vetor)."""
        dispositivos = sorted(corpus.trechos.values(), key=lambda d: d.ordem)
        if self.regra == "dispositivo":
            return [Trecho(d.id, d.texto, d.ordem, (Cobertura(d.id, True),)) for d in dispositivos]
        if self.regra == "artigo":
            return _por_artigo(dispositivos)
        if self.regra == "tamanho_fixo":
            return _por_tamanho_fixo(dispositivos, self.parametro("palavras"), self.parametro("sobreposicao"))
        if vetores is None:
            raise ErroDivisao("a divisão semântica usa os vetores do índice por dispositivo, que não vieram")
        return _semantica(dispositivos, vetores, self.parametro("trechos"))


def artigo_de(dispositivo: str) -> str:
    """O artigo de um id LexML: `art176_cpt_inc5` → `art176`; `art10-1_cpt` (o 10-A) → `art10-1`."""
    return dispositivo.split("_", 1)[0]


def _por_artigo(dispositivos: list[Dispositivo]) -> list[Trecho]:
    grupos: dict[str, list[Dispositivo]] = {}
    for d in dispositivos:
        grupos.setdefault(artigo_de(d.id), []).append(d)
    return [
        Trecho(
            artigo,
            "\n".join(d.texto for d in membros),
            membros[0].ordem,
            tuple(Cobertura(d.id, True) for d in membros),
        )
        for artigo, membros in grupos.items()
    ]


def _por_tamanho_fixo(dispositivos: list[Dispositivo], palavras: int, sobreposicao: int) -> list[Trecho]:
    corridas = [(p, d.id) for d in dispositivos for p in d.texto.split()]
    total_por_dispositivo: dict[str, int] = {}
    for _, dono in corridas:
        total_por_dispositivo[dono] = total_por_dispositivo.get(dono, 0) + 1
    passo = palavras - sobreposicao
    trechos: list[Trecho] = []
    inicio = 0
    while True:
        janela = corridas[inicio : inicio + palavras]
        trechos.append(_janela(len(trechos), janela, total_por_dispositivo))
        if inicio + palavras >= len(corridas):
            return trechos
        inicio += passo


def _janela(indice: int, janela: list[tuple[str, str]], total_por_dispositivo: Mapping[str, int]) -> Trecho:
    blocos: list[tuple[str, list[str]]] = []
    for palavra, dono in janela:
        if blocos and blocos[-1][0] == dono:
            blocos[-1][1].append(palavra)
        else:
            blocos.append((dono, [palavra]))
    # um dispositivo aparece num bloco só por janela, porque as palavras estão na ordem do corpus
    cobre = tuple(Cobertura(dono, len(palavras) == total_por_dispositivo[dono]) for dono, palavras in blocos)
    return Trecho(f"fixo-{indice:04d}", "\n".join(" ".join(p) for _, p in blocos), indice, cobre)


def _semantica(dispositivos: list[Dispositivo], vetores: Mapping[str, np.ndarray], quantos: int) -> list[Trecho]:
    if not 1 <= quantos <= len(dispositivos):
        raise ErroDivisao(f"a divisão semantica precisa de trechos entre 1 e {len(dispositivos)}")
    matriz = np.stack([np.asarray(vetores[d.id], dtype=np.float64) for d in dispositivos])
    matriz /= np.linalg.norm(matriz, axis=1, keepdims=True)
    semelhancas = np.sum(matriz[:-1] * matriz[1:], axis=1)  # a fronteira i fica entre o dispositivo i e o i + 1
    # as menores semelhanças viram corte, arredondadas na 6ª casa para o ruído do float32 não desempatar; no empate,
    # a fronteira mais cedo
    ordem = np.lexsort((np.arange(len(semelhancas)), np.round(semelhancas, 6)))
    cortes = sorted(int(i) + 1 for i in ordem[: quantos - 1])
    grupos = [dispositivos[a:b] for a, b in zip([0, *cortes], [*cortes, len(dispositivos)], strict=True)]
    return [
        Trecho(f"sem-{i:04d}", "\n".join(d.texto for d in grupo), i, tuple(Cobertura(d.id, True) for d in grupo))
        for i, grupo in enumerate(grupos)
    ]


def _inteiro_positivo(valor, minimo: int) -> bool:
    return isinstance(valor, int) and not isinstance(valor, bool) and valor >= minimo


def ler_divisao(bloco: str | Mapping | None) -> Divisao:
    """A divisão do bloco `trecho` da configuração: o texto da regra ou `{divisao: regra, <parâmetros>}`."""
    if bloco is None:
        return Divisao("dispositivo")
    if isinstance(bloco, str):
        bloco = {"divisao": bloco}
    regra = bloco.get("divisao")
    if regra not in REGRAS:
        raise ErroDivisao(f"divisão desconhecida: {regra}")
    esperados = PARAMETROS[regra]
    sobrando = sorted(set(bloco) - {"divisao", "entrega", *esperados})
    if sobrando:
        raise ErroDivisao(f"a divisão {regra} não aceita {', '.join(sobrando)}")
    minimos = {"palavras": 1, "sobreposicao": 0, "trechos": 1}
    for nome in esperados:
        if not _inteiro_positivo(bloco.get(nome), minimos[nome]):
            raise ErroDivisao(f"a divisão {regra} precisa de {nome} (inteiro, pelo menos {minimos[nome]})")
    if regra == "tamanho_fixo" and bloco["sobreposicao"] >= bloco["palavras"]:
        raise ErroDivisao("a divisão tamanho_fixo precisa de sobreposicao menor que palavras")
    entrega = bloco.get("entrega")
    if entrega is not None:
        if entrega not in ENTREGAS:
            raise ErroDivisao(f"entrega desconhecida: {entrega}")
        if regra != "dispositivo":
            raise ErroDivisao("a entrega por artigo só vale com a busca por dispositivo")
    return Divisao(regra, tuple((nome, bloco[nome]) for nome in esperados), entrega)
