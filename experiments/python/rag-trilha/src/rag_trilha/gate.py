"""O gate de abstenção do R7: decidir, pela maior nota do reranker, se a pergunta tem evidência para ser respondida.

Tudo aqui é puro, sem E/S: recebe dicionários já lidos e devolve números (research R6 do R7). As regras ficaram
fixadas no research antes de ler as notas:
- **nota:** a maior nota entre os candidatos de cada pergunta (R1);
- **separação:** a AUC de Mann–Whitney, com bootstrap estratificado (R2);
- **limiar:** o Youden nas outras perguntas, deixando a medida de fora (R3);
- **intervalos das recusas:** bootstrap estratificado e Wilson (R4).
"""

from __future__ import annotations

from dataclasses import dataclass

NOTAS = ("maior",)
LIMIARES = ("youden-loo",)
_CAMPOS = ("notas", "nota", "limiar", "reamostragens", "semente")


class ErroGate(Exception):
    """Configuração ou notas que não servem para o gate."""


@dataclass(frozen=True)
class ConfigGate:
    notas: str
    nota: str
    limiar: str
    reamostragens: int
    semente: int

    @classmethod
    def da_configuracao(cls, dados: dict) -> ConfigGate:
        bloco = dados.get("gate")
        if not isinstance(bloco, dict):
            raise ErroGate(f"a configuração {dados.get('nome')} não tem o bloco gate")
        for campo in bloco:
            if campo not in _CAMPOS:
                raise ErroGate(f"campo desconhecido no bloco gate: {campo}")
        for campo in _CAMPOS:
            if campo not in bloco:
                raise ErroGate(f"falta {campo} no bloco gate")
        if bloco["nota"] not in NOTAS or bloco["limiar"] not in LIMIARES:
            raise ErroGate("o R7 mede só nota: maior e limiar: youden-loo")
        reamostragens = bloco["reamostragens"]
        if not isinstance(reamostragens, int) or isinstance(reamostragens, bool) or reamostragens < 1:
            raise ErroGate("reamostragens precisa ser um inteiro positivo")
        if not isinstance(bloco["semente"], int) or isinstance(bloco["semente"], bool):
            raise ErroGate("semente precisa ser um inteiro")
        return cls(notas=str(bloco["notas"]), nota=bloco["nota"], limiar=bloco["limiar"],
                   reamostragens=reamostragens, semente=bloco["semente"])


def conferir_notas(notas: dict, *, nome: str, versao_corpus: str, versao_conjunto, ids: list[str]) -> None:
    """Recusa notas incompletas, de outra versão ou sem alguma das perguntas: o gate não mede pela metade."""
    if notas.get("estado") != "completa":
        raise ErroGate(f"as notas {nome} não estão completas; o gate não mede com perguntas faltando")
    if notas.get("versao_corpus") != versao_corpus or str(notas.get("versao_conjunto")) != str(versao_conjunto):
        raise ErroGate(f"as notas {nome} são de outra versão do corpus ou do conjunto")
    com_pares = {p["pergunta"] for p in notas.get("perguntas") or [] if p.get("pares")}
    faltam = [i for i in ids if i not in com_pares]
    if faltam:
        raise ErroGate(f"faltam notas para: {', '.join(faltam)}")
