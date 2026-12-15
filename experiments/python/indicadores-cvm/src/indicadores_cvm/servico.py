"""Casos de uso, sem FastAPI: valida as entradas, consulta a base e monta as respostas (FR-025)."""

from __future__ import annotations

from indicadores_cvm import catalogo, entradas, respostas
from indicadores_cvm.base import GerenciadorBase
from indicadores_cvm.config import Configuracao
from indicadores_cvm.erros import AnoNaoCarregado, NaoEncontrado


class Servico:
    def __init__(self, bases: GerenciadorBase, config: Configuracao, relogio) -> None:
        self._bases = bases
        self._config = config
        self._relogio = relogio

    def base_carregada(self) -> bool:
        base = self._bases.atual()
        return base is not None and bool(base.anos_carregados())

    def catalogo(self) -> dict:
        return {"dados": catalogo.como_documento()}

    def indicadores(self, codigo: str, inicio: str | None, fim: str | None, comparar: str | None = None) -> dict:
        # tudo validado antes de abrir a base
        codigo_cvm = entradas.codigo_cvm(codigo)
        entradas.comparar(comparar)
        hoje = self._relogio.hoje_sp()
        entradas.intervalo(inicio, fim, ano_corrente=hoje.year, ultimo_carregado=None, maximo=self._config.intervalo_max_anos)

        base = self._bases.atual()
        carregados = base.anos_carregados() if base is not None else []
        ano_inicio, ano_fim = entradas.intervalo(
            inicio, fim, ano_corrente=hoje.year, ultimo_carregado=max(carregados, default=None),
            maximo=self._config.intervalo_max_anos,
        )
        pedidos = list(range(ano_inicio, ano_fim + 1))
        usados = [ano for ano in pedidos if ano in carregados]
        if not usados:
            raise AnoNaoCarregado(pedidos)
        empresa = base.empresa(codigo_cvm)
        if empresa is None:
            raise NaoEncontrado(f"a empresa {codigo_cvm} não tem documento na base")

        documentos = base.documentos(codigo_cvm, ano_inicio, ano_fim)
        resultados = base.resultados(codigo_cvm, ano_inicio, ano_fim)
        anos = []
        for ano in pedidos:
            resultado = resultados.get(ano)
            anos.append(respostas.resultado_ano(
                ano,
                carregado=ano in carregados,
                documento=documentos.get(ano),
                resultado=resultado["valores"] if resultado else None,
                motivos=resultado["motivos"] if resultado else {},
                premissas=resultado["premissas"] if resultado else {},
                hoje=hoje,
            ))
        return {
            "dados": {
                "empresa": {"codigo_cvm": codigo_cvm, "cnpj": empresa["cnpj"], "nome": empresa["nome"]},
                "inicio": ano_inicio,
                "fim": ano_fim,
                "anos": anos,
                "premissas": respostas.premissas(),
            },
            "meta": respostas.meta(base.arquivos(usados)),
        }
