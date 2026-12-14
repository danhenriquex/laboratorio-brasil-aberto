"""Erros de domínio e seus tipos de problema (RFC 9457; ADR 0001; research.md, R13). Adaptado do E3.

Novos no E6: `servico-nao-configurado` (sem chave), `credenciais-recusadas` (401 ou 403 da fonte) e
`servico-no-limite` (fila do limitador ou máximo de tarefas, com `Retry-After`). Os erros da fonte levam o
`motivo` usado pelo backoff e pelas métricas (`limite`, `5xx`, `conexao` ou `tempo`).
"""

from __future__ import annotations

PREFIXO_URN = "urn:brasil-aberto:problema:"


class ErroDominio(Exception):
    tipo = "erro-interno"
    titulo = "Erro interno do serviço"
    status = 500

    def __init__(
        self,
        detalhe: str,
        *,
        parte: str | None = None,
        erros: list[dict[str, str]] | None = None,
        retry_after: int | None = None,
        motivo: str | None = None,
    ) -> None:
        """`parte` diz qual parte da resposta falhou, por exemplo um mês ou um programa (FR-036)."""
        if parte is not None:
            detalhe = f"{parte}: {detalhe}"
        super().__init__(detalhe)
        self.detalhe = detalhe
        self.parte = parte
        self.erros = erros
        self.retry_after = retry_after
        self.motivo = motivo

    @property
    def urn(self) -> str:
        return PREFIXO_URN + self.tipo

    def da_parte(self, parte: str) -> ErroDominio:
        """O mesmo erro, citando a parte. Um erro que já cita uma parte fica como está."""
        if self.parte is not None:
            return self
        novo = type(self)(self.detalhe, parte=parte, erros=self.erros, retry_after=self.retry_after, motivo=self.motivo)
        return novo

    def problema(self, correlacao_id: str) -> dict:
        corpo = {
            "type": self.urn,
            "title": self.titulo,
            "status": self.status,
            "detail": self.detalhe,
            "correlacao_id": correlacao_id,
        }
        if self.erros:
            corpo["erros"] = self.erros
        return corpo


class EntradaInvalida(ErroDominio):
    tipo = "entrada-invalida"
    titulo = "Entrada inválida"
    status = 400


class NaoEncontrado(ErroDominio):
    tipo = "nao-encontrado"
    titulo = "Não encontrado"
    status = 404


class ServicoNaoConfigurado(ErroDominio):
    tipo = "servico-nao-configurado"
    titulo = "Serviço não configurado para consultar a fonte"
    status = 503


class CredenciaisRecusadas(ErroDominio):
    tipo = "credenciais-recusadas"
    titulo = "A fonte recusou as credenciais do serviço"
    status = 502


class ServicoNoLimite(ErroDominio):
    tipo = "servico-no-limite"
    titulo = "Serviço no limite de consultas à fonte"
    status = 503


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


# Falhas que permitem servir uma cópia vencida (FR-034; research.md, R13).
ERROS_DE_FONTE = (
    FonteIndisponivel,
    FonteLenta,
    RespostaInesperada,
    CredenciaisRecusadas,
    ServicoNaoConfigurado,
    ServicoNoLimite,
)
# Falhas passageiras: o backoff tenta de novo (research.md, R8).
ERROS_PASSAGEIROS = (FonteIndisponivel, FonteLenta)
