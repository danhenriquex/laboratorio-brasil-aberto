"""O conjunto de avaliação: leitura, schema, regras entre campos, conferência contra o corpus e contagens (US1).

O schema é o de `specs/014-rag-conjunto-avaliacao/contracts/conjunto.schema.json`, copiado para o pacote; um teste
confere que as duas cópias são iguais. O YAML é lido sem converter datas, para `conferida_em` continuar texto.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

from rag_trilha.corpus import Corpus

ESQUEMA = json.loads(resources.files("rag_trilha").joinpath("esquemas/conjunto.schema.json").read_text(encoding="utf-8"))
_VALIDADOR = Draft202012Validator(ESQUEMA, format_checker=Draft202012Validator.FORMAT_CHECKER)

GANHO = {"essencial": 2, "relacionado": 1, "nao_se_aplica": 0}
TIPOS = ("literal", "parafrase", "varias_normas", "fora_do_escopo", "caso_concreto", "varios_saltos")


class ErroConjunto(Exception):
    def __init__(self, mensagem: str, saida: int = 2) -> None:
        super().__init__(mensagem)
        self.saida = saida


class _Carregador(yaml.SafeLoader):
    """SafeLoader sem a conversão implícita de datas."""


_Carregador.yaml_implicit_resolvers = {
    inicial: [r for r in resolvedores if r[0] != "tag:yaml.org,2002:timestamp"]
    for inicial, resolvedores in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


def carregar_yaml(caminho: Path) -> dict:
    try:
        dados = yaml.load(caminho.read_text(encoding="utf-8"), Loader=_Carregador)  # noqa: S506 (SafeLoader)
    except yaml.YAMLError as erro:
        raise ErroConjunto(f"{caminho}: YAML inválido: {erro}") from erro
    if not isinstance(dados, dict):
        raise ErroConjunto(f"{caminho}: o conjunto precisa ser um mapa com versao_do_conjunto, corpus e perguntas")
    return dados


@dataclass(frozen=True)
class Marcacao:
    dispositivo: str
    nivel: str

    @property
    def ganho(self) -> int:
        return GANHO[self.nivel]


@dataclass(frozen=True)
class Pergunta:
    id: str
    texto: str
    tipo: str
    comportamento: str
    marcacoes: tuple[Marcacao, ...]
    grupo: str | None = None
    fato: str | None = None
    conferida_por: str | None = None
    conferida_em: str | None = None
    nota: str | None = None

    @property
    def essenciais(self) -> set[str]:
        return {m.dispositivo for m in self.marcacoes if m.nivel == "essencial"}

    @property
    def aprovada(self) -> bool:
        return bool(self.conferida_por and self.conferida_em)

    def ganho(self, dispositivo: str) -> int:
        for marcacao in self.marcacoes:
            if marcacao.dispositivo == dispositivo:
                return marcacao.ganho
        return 0

    def nivel(self, dispositivo: str) -> str | None:
        for marcacao in self.marcacoes:
            if marcacao.dispositivo == dispositivo:
                return marcacao.nivel
        return None


@dataclass(frozen=True)
class Conjunto:
    versao: int
    corpus: dict
    perguntas: tuple[Pergunta, ...]

    def aprovadas(self) -> list[Pergunta]:
        return [p for p in self.perguntas if p.aprovada]

    def pergunta(self, id_: str) -> Pergunta:
        for p in self.perguntas:
            if p.id == id_:
                return p
        raise KeyError(id_)


@dataclass(frozen=True)
class Resumo:
    total: int
    aprovadas: int
    por_tipo: dict[str, int]
    grupos: dict[str, list[str]]
    faltam_aprovar: list[str]
    sem_essenciais: list[str] = field(default_factory=list)


def _erros_do_schema(dados: dict) -> list[str]:
    linhas = []
    perguntas = dados.get("perguntas") if isinstance(dados.get("perguntas"), list) else []
    for erro in sorted(_VALIDADOR.iter_errors(dados), key=lambda e: list(map(str, e.absolute_path))):
        caminho = list(erro.absolute_path)
        if len(caminho) >= 2 and caminho[0] == "perguntas" and isinstance(caminho[1], int):
            pergunta = perguntas[caminho[1]] if caminho[1] < len(perguntas) else {}
            id_ = pergunta.get("id", f"#{caminho[1] + 1}") if isinstance(pergunta, dict) else f"#{caminho[1] + 1}"
            campo = ".".join(map(str, caminho[2:])) or "pergunta"
            linhas.append(f"pergunta {id_}: {campo}: {erro.message}")
        else:
            campo = ".".join(map(str, caminho)) or "conjunto"
            linhas.append(f"{campo}: {erro.message}")
    return linhas


def _montar(dados: dict) -> Conjunto:
    perguntas = tuple(
        Pergunta(
            id=p["id"],
            texto=p["texto"],
            tipo=p["tipo"],
            comportamento=p["comportamento"],
            marcacoes=tuple(Marcacao(m["dispositivo"], m["nivel"]) for m in p["marcacoes"]),
            grupo=p.get("grupo"),
            fato=p.get("fato"),
            conferida_por=p.get("conferida_por"),
            conferida_em=p.get("conferida_em"),
            nota=p.get("nota"),
        )
        for p in dados["perguntas"]
    )
    return Conjunto(versao=dados["versao_do_conjunto"], corpus=dict(dados["corpus"]), perguntas=perguntas)


def _erros_entre_campos(conjunto: Conjunto) -> list[str]:
    linhas = []
    vistos: Counter = Counter(p.id for p in conjunto.perguntas)
    linhas += [f"pergunta {id_}: id repetido ({n} vezes)" for id_, n in vistos.items() if n > 1]

    for pergunta in conjunto.perguntas:
        repetidos = [d for d, n in Counter(m.dispositivo for m in pergunta.marcacoes).items() if n > 1]
        linhas += [f"pergunta {pergunta.id}: dispositivo {d} marcado mais de uma vez" for d in repetidos]

    for grupo, membros in _grupos(conjunto).items():
        perguntas = [conjunto.pergunta(id_) for id_ in membros]
        if len(perguntas) < 2:
            linhas.append(f"grupo {grupo}: precisa de pelo menos duas perguntas, tem {len(perguntas)}")
            continue
        if len({frozenset(p.essenciais) for p in perguntas}) == 1:
            linhas.append(f"grupo {grupo}: todas as perguntas têm os mesmos essenciais; o fato precisa mudar a relevância")
        fatos = Counter(p.fato for p in perguntas)
        linhas += [f"grupo {grupo}: o fato {f!r} se repete" for f, n in fatos.items() if n > 1]
    return linhas


def _grupos(conjunto: Conjunto) -> dict[str, list[str]]:
    grupos: dict[str, list[str]] = {}
    for pergunta in conjunto.perguntas:
        if pergunta.grupo:
            grupos.setdefault(pergunta.grupo, []).append(pergunta.id)
    return grupos


def validar(dados: dict) -> Conjunto:
    erros = _erros_do_schema(dados)
    if erros:
        raise ErroConjunto("o conjunto não segue o schema:\n" + "\n".join(erros))
    conjunto = _montar(dados)
    erros = _erros_entre_campos(conjunto)
    if erros:
        raise ErroConjunto("o conjunto foi recusado:\n" + "\n".join(erros))
    return conjunto


def ler_conjunto(caminho: Path) -> Conjunto:
    return validar(carregar_yaml(caminho))


def conferir_contra_corpus(conjunto: Conjunto, corpus: Corpus) -> None:
    """Recusa o conjunto inteiro se alguma marcação não for um trecho da versão do corpus (FR-005)."""
    if conjunto.corpus["versao"] != corpus.versao:
        raise ErroConjunto(f"o conjunto é da versão {conjunto.corpus['versao']} do corpus, e o corpus lido é a versão {corpus.versao}")
    linhas = []
    for pergunta in conjunto.perguntas:
        for marcacao in pergunta.marcacoes:
            if not corpus.existe(marcacao.dispositivo):
                linhas.append(f"pergunta {pergunta.id}: dispositivo {marcacao.dispositivo} não existe na versão {corpus.versao}")
            elif not corpus.tem_texto(marcacao.dispositivo):
                linhas.append(
                    f"pergunta {pergunta.id}: dispositivo {marcacao.dispositivo} não tem texto próprio; marque o caput ou os filhos"
                )
    if linhas:
        raise ErroConjunto("o conjunto foi recusado inteiro:\n" + "\n".join(linhas))


def contagens(conjunto: Conjunto) -> Resumo:
    por_tipo: dict[str, int] = {}
    for pergunta in conjunto.perguntas:
        por_tipo[pergunta.tipo] = por_tipo.get(pergunta.tipo, 0) + 1
    return Resumo(
        total=len(conjunto.perguntas),
        aprovadas=len(conjunto.aprovadas()),
        por_tipo=por_tipo,
        grupos=_grupos(conjunto),
        faltam_aprovar=[p.id for p in conjunto.perguntas if not p.aprovada],
        sem_essenciais=[p.id for p in conjunto.perguntas if not p.essenciais],
    )


# --- revisão e aprovação (T009) ----------------------------------------------------------------------------------

_NIVEIS = (("essencial", "Essencial"), ("relacionado", "Relacionado"), ("nao_se_aplica", "Não se aplica"))


def gerar_revisao(conjunto: Conjunto, corpus: Corpus) -> str:
    """O markdown para quem estuda: cada pergunta com o texto de cada dispositivo marcado, por nível."""
    resumo = contagens(conjunto)
    linhas = [
        "# Revisão do conjunto de avaliação",
        "",
        f"Conjunto versão {conjunto.versao}; corpus {conjunto.corpus['norma']}, versão `{corpus.versao}`.",
        f"{resumo.total} perguntas, {resumo.aprovadas} aprovadas.",
        "",
        "Para cada pergunta, confira se os níveis fazem sentido diante do texto da lei:",
        "",
        "- **essencial** (ganho 2): sem ele a resposta fica errada ou incompleta;",
        "- **relacionado** (ganho 1): ajuda, mas a resposta fica certa sem ele;",
        "- **não se aplica** (ganho 0): parece relevante, mas os fatos da pergunta o excluem; citá-lo é erro.",
        "",
        "Gerado por `rag-trilha revisar`; aprove com `rag-trilha aprovar <id>... --por <nome>`.",
    ]
    for pergunta in conjunto.perguntas:
        situacao = (
            f"aprovada por {pergunta.conferida_por} em {pergunta.conferida_em}" if pergunta.aprovada else "a aprovar"
        )
        linhas += ["", f"## {pergunta.id}", "", f"> {pergunta.texto}", ""]
        linhas.append(f"- Tipo: `{pergunta.tipo}`; comportamento esperado: `{pergunta.comportamento}`")
        if pergunta.grupo:
            linhas.append(f"- Grupo de variação `{pergunta.grupo}`, fato: **{pergunta.fato}**")
        linhas.append(f"- Situação: {situacao}")
        if pergunta.nota:
            linhas.append(f"- Nota: {pergunta.nota}")
        if not pergunta.marcacoes:
            linhas += ["", "Sem dispositivos marcados: a pergunta fica fora das métricas de busca."]
            continue
        if not pergunta.essenciais:
            linhas += ["", "Sem essenciais: a pergunta fica fora das métricas de busca."]
        for nivel, titulo in _NIVEIS:
            marcadas = [m for m in pergunta.marcacoes if m.nivel == nivel]
            if not marcadas:
                continue
            linhas += ["", f"### {titulo}", ""]
            for marcacao in marcadas:
                trecho = corpus.trechos.get(marcacao.dispositivo)
                if trecho is None:
                    linhas.append(f"- `{marcacao.dispositivo}`: não é um trecho desta versão do corpus")
                    continue
                linhas.append(f"- **{trecho.rotulo}** (`{trecho.id}`, {trecho.estado})")
                linhas.append(f"  > {trecho.texto}")
                for alteracao in trecho.alteracoes:
                    linhas.append(f"  - _{alteracao}_")
    return "\n".join(linhas) + "\n"


class _Fluxo(dict):
    """Mapa gravado numa linha só (as marcações)."""


class _Gravador(yaml.SafeDumper):
    pass


_Gravador.add_representer(_Fluxo, lambda d, dados: d.represent_mapping("tag:yaml.org,2002:map", dados, flow_style=True))


def gravar_yaml(caminho: Path, dados: dict) -> None:
    for pergunta in dados.get("perguntas", []):
        pergunta["marcacoes"] = [_Fluxo(m) for m in pergunta.get("marcacoes", [])]
    texto = yaml.dump(dados, Dumper=_Gravador, allow_unicode=True, sort_keys=False, width=120)
    provisorio = caminho.with_suffix(".parcial")
    provisorio.write_text(texto, encoding="utf-8")
    provisorio.replace(caminho)


def aprovar(caminho: Path, ids: list[str], *, por: str, hoje) -> list[str]:
    """Grava `conferida_por` e `conferida_em` nas perguntas pedidas. Reaprovar sobe a versão do conjunto."""
    dados = carregar_yaml(caminho)
    validar(dados)
    por_id = {p["id"]: p for p in dados["perguntas"]}
    desconhecidos = [id_ for id_ in ids if id_ not in por_id]
    if desconhecidos:
        raise ErroConjunto(f"perguntas que não estão no conjunto: {', '.join(desconhecidos)}")
    if not por.strip():
        raise ErroConjunto("diga quem aprovou com --por")
    reaprovadas = False
    for id_ in dict.fromkeys(ids):
        pergunta = por_id[id_]
        reaprovadas |= "conferida_por" in pergunta
        pergunta["conferida_por"] = por.strip()
        pergunta["conferida_em"] = hoje.isoformat()
    if reaprovadas:
        dados["versao_do_conjunto"] += 1
    validar(dados)
    gravar_yaml(caminho, dados)
    return list(dict.fromkeys(ids))
