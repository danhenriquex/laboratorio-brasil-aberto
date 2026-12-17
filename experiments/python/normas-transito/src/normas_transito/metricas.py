"""Métricas no formato do Prometheus, com os nomes do contrato. Adaptado do E3."""

from __future__ import annotations

from collections.abc import Mapping

from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Gauge, Histogram, generate_latest

_FAIXAS_FONTE_S = (0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 15.0)


class Metricas:
    """Um registro por app, para os testes não compartilharem contadores."""

    def __init__(self) -> None:
        self.registro = CollectorRegistry()
        self.pedidos = Counter(
            "normas_transito_pedidos", "Pedidos atendidos, por modelo de rota e status.", ["rota", "status"],
            registry=self.registro,
        )
        self.erros = Counter(
            "normas_transito_erros", "Erros devolvidos, por tipo de problema.", ["tipo"], registry=self.registro
        )
        self.copia = Counter(
            "normas_transito_copia",
            "Uso da cópia guardada: acerto, renovada, mesma_versao ou desatualizado.",
            ["resultado"],
            registry=self.registro,
        )
        self.fonte = Histogram(
            "normas_transito_fonte_duracao_segundos",
            "Duração das consultas ao normas.leg.br.",
            ["recurso"],
            buckets=_FAIXAS_FONTE_S,
            registry=self.registro,
        )
        self.anotacoes = Gauge(
            "normas_transito_leitura_anotacoes",
            "Anotações lidas por tipo na compilação em uso.",
            ["tipo"],
            registry=self.registro,
        )

    def observar_fonte(self, recurso: str, segundos: float) -> None:
        self.fonte.labels(recurso=recurso).observe(segundos)

    def registrar_copia(self, resultado: str) -> None:
        self.copia.labels(resultado=resultado).inc()

    def definir_anotacoes(self, contagem: Mapping[str, int]) -> None:
        self.anotacoes.clear()
        for tipo, quantidade in contagem.items():
            self.anotacoes.labels(tipo=tipo).set(quantidade)

    def registrar_pedido(self, rota: str, status: int, tipo_erro: str | None) -> None:
        self.pedidos.labels(rota=rota, status=str(status)).inc()
        if tipo_erro:
            self.erros.labels(tipo=tipo_erro).inc()

    def exportar(self) -> tuple[bytes, str]:
        return generate_latest(self.registro), CONTENT_TYPE_LATEST
