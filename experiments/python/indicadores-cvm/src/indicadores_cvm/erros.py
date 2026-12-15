"""Erros de domínio e seus tipos de problema (RFC 9457; ADR 0001). Adaptado do E6.

Os tipos que chegam ao consumidor são os do contrato: `entrada-invalida`, `nao-encontrado`, `ano-nao-carregado`,
`carga-em-andamento` e `erro-interno`. Os erros da fonte (`FonteIndisponivel`, `FonteLenta`, `RespostaInesperada` e
`AnoNaoPublicado`) acontecem dentro de uma carga, em segundo plano, e viram o `erro` da carga, nunca uma resposta.
"""

from __future__ import annotations

PREFIXO_URN = "urn:brasil-aberto:problema:"


class ErroDominio(Exception):
    tipo = "erro-interno"
    titulo = "Erro interno do serviço"
    status = 500

    def __init__(self, detalhe: str, *, erros: list[dict[str, str]] | None = None) -> None:
        super().__init__(detalhe)
        self.detalhe = detalhe
        self.erros = erros

    @property
    def urn(self) -> str:
        return PREFIXO_URN + self.tipo

    def extras(self) -> dict:
        """Campos a mais do problema, por tipo."""
        return {"erros": self.erros} if self.erros else {}

    def cabecalhos(self) -> dict[str, str]:
        return {}

    def problema(self, correlacao_id: str) -> dict:
        return {
            "type": self.urn,
            "title": self.titulo,
            "status": self.status,
            "detail": self.detalhe,
            "correlacao_id": correlacao_id,
            **self.extras(),
        }


class EntradaInvalida(ErroDominio):
    tipo = "entrada-invalida"
    titulo = "Entrada inválida"
    status = 400

    def __init__(self, campo: str, mensagem: str) -> None:
        super().__init__(f"{campo}: {mensagem}", erros=[{"campo": campo, "mensagem": mensagem}])


class NaoEncontrado(ErroDominio):
    tipo = "nao-encontrado"
    titulo = "Não encontrado"
    status = 404


class AnoNaoCarregado(ErroDominio):
    tipo = "ano-nao-carregado"
    titulo = "Ano não carregado"
    status = 404

    def __init__(self, anos: list[int]) -> None:
        lista = ", ".join(str(a) for a in anos)
        inicio = f"nenhum dos anos pedidos está na base: {lista}." if anos else "a base está vazia."
        super().__init__(f"{inicio} Peça uma carga em POST /v1/cargas.")
        self.anos = list(anos)

    def extras(self) -> dict:
        return {"anos": self.anos}


class CargaEmAndamento(ErroDominio):
    tipo = "carga-em-andamento"
    titulo = "Carga em andamento"
    status = 409

    def __init__(self, id_carga: str) -> None:
        super().__init__(f"já há uma carga em andamento: {id_carga}")
        self.id_carga = id_carga

    def cabecalhos(self) -> dict[str, str]:
        return {"Location": f"/v1/cargas/{self.id_carga}"}


class ErroInterno(ErroDominio):
    pass


class ErroDeFonte(ErroDominio):
    """Falha ao baixar ou ler um arquivo da CVM. Vira o `erro` da carga."""


class FonteIndisponivel(ErroDeFonte):
    tipo = "fonte-indisponivel"
    titulo = "Fonte indisponível"


class FonteLenta(ErroDeFonte):
    tipo = "fonte-lenta"
    titulo = "Fonte lenta"


class RespostaInesperada(ErroDeFonte):
    tipo = "resposta-inesperada-da-fonte"
    titulo = "Resposta inesperada da fonte"


class AnoNaoPublicado(ErroDeFonte):
    tipo = "ano-nao-publicado"
    titulo = "Ano não publicado pela fonte"
