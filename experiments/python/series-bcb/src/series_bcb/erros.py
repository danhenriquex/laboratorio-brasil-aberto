"""Erros de domínio e seus tipos de problema (RFC 9457; ADR 0001; research.md, R10)."""

from __future__ import annotations

PREFIXO_URN = "urn:brasil-aberto:problema:"


class ErroDominio(Exception):
    tipo = "erro-interno"
    titulo = "Erro interno do serviço"
    status = 500

    def __init__(self, detalhe: str, *, serie: tuple[str, str] | None = None) -> None:
        """`serie` é o código e o nome da série que falhou; entra no detalhe (FR-013)."""
        if serie is not None:
            codigo, nome = serie
            detalhe = f"série {codigo} ({nome}): {detalhe}"
        super().__init__(detalhe)
        self.detalhe = detalhe
        self.serie = serie

    @property
    def urn(self) -> str:
        return PREFIXO_URN + self.tipo

    def da_serie(self, codigo: str, nome: str) -> ErroDominio:
        """O mesmo erro, citando a série. Um erro que já cita uma série fica como está."""
        if self.serie is not None:
            return self
        return type(self)(self.detalhe, serie=(codigo, nome))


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
