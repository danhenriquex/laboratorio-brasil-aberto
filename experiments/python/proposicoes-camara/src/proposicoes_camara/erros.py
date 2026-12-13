"""Erros de domínio e seus tipos de problema (RFC 9457; ADR 0001; research.md, R12). Adaptado do E2."""

from __future__ import annotations

PREFIXO_URN = "urn:brasil-aberto:problema:"


class ErroDominio(Exception):
    tipo = "erro-interno"
    titulo = "Erro interno do serviço"
    status = 500

    def __init__(self, detalhe: str, *, parte: str | None = None) -> None:
        """`parte` diz qual parte da resposta falhou (por exemplo, "autores da proposição 2256735"; FR-030)."""
        if parte is not None:
            detalhe = f"{parte}: {detalhe}"
        super().__init__(detalhe)
        self.detalhe = detalhe
        self.parte = parte

    @property
    def urn(self) -> str:
        return PREFIXO_URN + self.tipo

    def da_parte(self, parte: str) -> ErroDominio:
        """O mesmo erro, citando a parte. Um erro que já cita uma parte fica como está."""
        if self.parte is not None:
            return self
        return type(self)(self.detalhe, parte=parte)


class EntradaInvalida(ErroDominio):
    tipo = "entrada-invalida"
    titulo = "Entrada inválida"
    status = 400


class NaoEncontrado(ErroDominio):
    tipo = "nao-encontrado"
    titulo = "Não encontrado"
    status = 404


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


class ErroInterno(ErroDominio):
    pass


ERROS_DE_FONTE = (FonteIndisponivel, FonteLenta, RespostaInesperada)
