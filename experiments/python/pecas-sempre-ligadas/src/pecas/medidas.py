"""Medidas com procedência (FR-009) e a gravação em JSON em `specs/013-pecas-sempre-ligadas/medidas/`."""

from __future__ import annotations

import json
import os
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

PECAS = {"keycloak", "postgres"}
GRANDEZAS = {
    "partida_s", "memoria_repouso_mb", "memoria_max_mb", "logins_falhos", "tamanho_tabela_mb",
    "tamanho_indices_mb", "tamanho_banco_mb", "linhas", "latencia_ms",
}
ESTATISTICAS = {"unica", "mediana", "p50", "p95", "p99", "max"}
PASTA_MEDIDAS = Path(__file__).resolve().parents[5] / "specs" / "013-pecas-sempre-ligadas" / "medidas"


@dataclass(frozen=True)
class Medida:
    peca: str
    grandeza: str
    valor: float
    estatistica: str
    repeticoes: int
    limite_memoria_mb: int | None
    configuracao: dict
    metodo: str
    medido_em: datetime
    extra: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.peca not in PECAS:
            raise ValueError(f"peca desconhecida: {self.peca}")
        if self.grandeza not in GRANDEZAS:
            raise ValueError(f"grandeza desconhecida: {self.grandeza}")
        if self.estatistica not in ESTATISTICAS:
            raise ValueError(f"estatistica desconhecida: {self.estatistica}")
        if self.valor < 0:
            raise ValueError("valor não pode ser negativo")
        if self.repeticoes < 1:
            raise ValueError("repeticoes precisa ser ao menos 1")
        if self.grandeza == "partida_s" and self.estatistica != "unica" and self.repeticoes < 3:
            raise ValueError("partida precisa de ao menos 3 repetições (FR-001)")
        if self.grandeza == "latencia_ms" and self.estatistica != "unica" and self.repeticoes < 100:
            raise ValueError("latência precisa de ao menos 100 repetições (SC-003)")
        if self.peca == "keycloak" and self.limite_memoria_mb is None:
            raise ValueError("limite_memoria_mb é obrigatório para o Keycloak (R4)")
        if self.medido_em.utcoffset() != timedelta(0):
            raise ValueError("medido_em precisa estar em UTC")


def _serializar(medida: Medida) -> dict:
    dados = asdict(medida)
    dados["medido_em"] = medida.medido_em.isoformat()
    return dados


def _segredos(ambiente: Mapping[str, str]) -> list[str]:
    return [v for k, v in ambiente.items() if "SENHA" in k and v]


def gravar(medidas: Iterable[Medida], caminho: Path, ambiente: Mapping[str, str] | None = None) -> Path:
    """Grava as medidas em JSON. Recusa se o texto contiver o valor de alguma variável de senha (Constituição IX)."""
    texto = json.dumps([_serializar(m) for m in medidas], ensure_ascii=False, indent=2)
    if any(s in texto for s in _segredos(os.environ if ambiente is None else ambiente)):
        raise ValueError("a medida contém um segredo do ambiente; nada foi gravado")
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(texto + "\n")
    return caminho


def gravar_json(dados: object, caminho: Path, ambiente: Mapping[str, str] | None = None) -> Path:
    """Grava um JSON qualquer (rodadas, conferências) com a mesma proteção contra segredos."""
    texto = json.dumps(dados, ensure_ascii=False, indent=2, default=str)
    if any(s in texto for s in _segredos(os.environ if ambiente is None else ambiente)):
        raise ValueError("o conteúdo contém um segredo do ambiente; nada foi gravado")
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(texto + "\n")
    return caminho
