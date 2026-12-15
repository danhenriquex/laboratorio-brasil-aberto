"""Validação das entradas do consumidor, antes de tocar na base (data-model.md, "Entradas do consumidor"; FR-025).

Toda recusa é `EntradaInvalida` com `erros` = [{campo, mensagem}].
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from indicadores_cvm.erros import EntradaInvalida

PRIMEIRO_ANO = 2010
ANOS_PADRAO = 5
ITENS_PADRAO = 20
ITENS_MAX = 100
ANOS_CARGA_MAX = 20

_DIGITOS = re.compile(r"\d+")


def _inteiro(campo: str, valor: str) -> int:
    if not _DIGITOS.fullmatch(valor):
        raise EntradaInvalida(campo, f"precisa ser um número inteiro, recebi {valor!r}")
    return int(valor)


def codigo_cvm(valor: str) -> str:
    """1 a 6 dígitos; normalizado com zeros à esquerda para 6 (`9512` → `009512`)."""
    if not re.fullmatch(r"\d{1,6}", valor):
        raise EntradaInvalida("codigo_cvm", f"precisa ter de 1 a 6 dígitos, recebi {valor!r}")
    return valor.zfill(6)


def intervalo(
    inicio: str | None,
    fim: str | None,
    *,
    ano_corrente: int,
    ultimo_carregado: int | None,
    maximo: int,
) -> tuple[int, int]:
    """Anos de 2010 até o corrente; `inicio ≤ fim`; no máximo `maximo` anos.

    Sem `fim`: o último ano carregado (o ano corrente, com a base vazia). Sem `inicio`: `fim − 4`, sem passar de 2010.
    """
    faixa = f"de {PRIMEIRO_ANO} até {ano_corrente}"
    if fim is None:
        ano_fim = ultimo_carregado if ultimo_carregado is not None else ano_corrente
    else:
        ano_fim = _inteiro("fim", fim)
        if not PRIMEIRO_ANO <= ano_fim <= ano_corrente:
            raise EntradaInvalida("fim", f"precisa ser um ano {faixa}, recebi {ano_fim}")
    if inicio is None:
        ano_inicio = max(PRIMEIRO_ANO, ano_fim - (min(ANOS_PADRAO, maximo) - 1))
    else:
        ano_inicio = _inteiro("inicio", inicio)
        if not PRIMEIRO_ANO <= ano_inicio <= ano_corrente:
            raise EntradaInvalida("inicio", f"precisa ser um ano {faixa}, recebi {ano_inicio}")
    if ano_inicio > ano_fim:
        raise EntradaInvalida("inicio", f"precisa ser menor ou igual a fim ({ano_fim}), recebi {ano_inicio}")
    if ano_fim - ano_inicio + 1 > maximo:
        raise EntradaInvalida(
            "inicio", f"o intervalo pode ter no máximo {maximo} anos, recebi {ano_fim - ano_inicio + 1} ({ano_inicio}–{ano_fim})"
        )
    return ano_inicio, ano_fim


def comparar(valor: str | None) -> bool:
    """Booleano, padrão `false`."""
    if valor is None:
        return False
    if valor not in ("true", "false"):
        raise EntradaInvalida("comparar", f"precisa ser true ou false, recebi {valor!r}")
    return valor == "true"


def sem_acentos(texto: str) -> str:
    """Minúsculas e sem acentos: a forma em que nomes são comparados."""
    decomposto = unicodedata.normalize("NFKD", texto.casefold())
    return "".join(c for c in decomposto if not unicodedata.combining(c))


@dataclass(frozen=True)
class Busca:
    busca: str | None
    cnpj: str | None
    pagina: int
    itens: int


def busca_empresas(busca: str | None, cnpj: str | None, pagina: str | None, itens: str | None) -> Busca:
    """`busca` (2 a 100 caracteres) ou `cnpj` (14 dígitos, com ou sem `.`, `/` e `-`), nunca os dois nem nenhum."""
    if (busca is None) == (cnpj is None):
        raise EntradaInvalida("busca", "informe busca ou cnpj, e só um deles")
    termo = None
    if busca is not None:
        termo = " ".join(busca.split())
        if not 2 <= len(termo) <= 100:
            raise EntradaInvalida("busca", f"precisa ter de 2 a 100 caracteres, recebi {len(termo)}")
        termo = sem_acentos(termo)
    digitos = None
    if cnpj is not None:
        digitos = re.sub(r"[./-]", "", cnpj.strip())
        if not re.fullmatch(r"\d{14}", digitos):
            raise EntradaInvalida("cnpj", f"precisa ter 14 dígitos, com ou sem . / e -, recebi {cnpj!r}")
    numero_pagina = 1 if pagina is None else _inteiro("pagina", pagina)
    if numero_pagina < 1:
        raise EntradaInvalida("pagina", f"precisa ser maior ou igual a 1, recebi {numero_pagina}")
    numero_itens = ITENS_PADRAO if itens is None else _inteiro("itens", itens)
    if not 1 <= numero_itens <= ITENS_MAX:
        raise EntradaInvalida("itens", f"precisa estar entre 1 e {ITENS_MAX}, recebi {numero_itens}")
    return Busca(termo, digitos, numero_pagina, numero_itens)


def anos_da_carga(anos: object, *, ano_corrente: int) -> list[int]:
    """Lista de 1 a 20 anos distintos, de 2010 até o ano corrente. Devolve em ordem."""
    if not isinstance(anos, list) or not 1 <= len(anos) <= ANOS_CARGA_MAX:
        raise EntradaInvalida("anos", f"precisa ser uma lista de 1 a {ANOS_CARGA_MAX} anos")
    for ano in anos:
        if type(ano) is not int or not PRIMEIRO_ANO <= ano <= ano_corrente:
            raise EntradaInvalida("anos", f"cada ano precisa ser um inteiro de {PRIMEIRO_ANO} até {ano_corrente}, recebi {ano!r}")
    if len(set(anos)) != len(anos):
        raise EntradaInvalida("anos", "os anos precisam ser distintos")
    return sorted(anos)
