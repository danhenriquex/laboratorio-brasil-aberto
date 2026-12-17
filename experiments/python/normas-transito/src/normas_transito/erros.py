"""Erros de domínio e seus tipos de problema (RFC 9457; ADR 0001). Adaptado do E3.

`NaoEncontrado` leva `cobertura`: o que o serviço cobre, para o "não encontrei" (FR-007).
"""

from __future__ import annotations

PREFIXO_URN = "urn:brasil-aberto:problema:"


class ErroDominio(Exception):
    tipo = "erro-interno"
    titulo = "Erro interno do serviço"
    status = 500

    def __init__(self, detalhe: str) -> None:
        super().__init__(detalhe)
        self.detalhe = detalhe

    @property
    def urn(self) -> str:
        return PREFIXO_URN + self.tipo


class EntradaInvalida(ErroDominio):
    tipo = "entrada-invalida"
    titulo = "Entrada inválida"
    status = 400


class NaoEncontrado(ErroDominio):
    tipo = "nao-encontrado"
    titulo = "Não encontrado"
    status = 404

    def __init__(self, detalhe: str, *, cobertura: str | None = None) -> None:
        super().__init__(detalhe)
        self.cobertura = cobertura


class FonteIndisponivel(ErroDominio):
    tipo = "fonte-indisponivel"
    titulo = "Fonte indisponível"
    status = 502


class FonteLenta(ErroDominio):
    tipo = "fonte-lenta"
    titulo = "Fonte lenta"
    status = 504


class RespostaInesperada(ErroDominio):
    tipo = "resposta-inesperada-da-fonte"
    titulo = "Resposta inesperada da fonte"
    status = 502


class ErroLeitura(RespostaInesperada):
    """A compilação não tem a estrutura esperada (FR-012): nada da leitura é usado."""


class ErroInterno(ErroDominio):
    pass


ERROS_DE_FONTE = (FonteIndisponivel, FonteLenta, RespostaInesperada)
