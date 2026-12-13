"""Métricas no formato do Prometheus, com os nomes do contrato (research.md, R14). Adaptado do E1."""

from __future__ import annotations

from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Histogram, generate_latest

_FAIXAS_FONTE_S = (0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)


class Metricas:
    """Um registro por app, para os testes não compartilharem contadores."""

    def __init__(self) -> None:
        self.registro = CollectorRegistry()
        self.pedidos = Counter(
            "series_bcb_pedidos", "Pedidos atendidos, por modelo de rota e status.", ["rota", "status"], registry=self.registro
        )
        self.erros = Counter("series_bcb_erros", "Erros devolvidos, por tipo de problema.", ["tipo"], registry=self.registro)
        self.cache = Counter(
            "series_bcb_cache",
            "Uso da cópia guardada, por fonte: acerto, falta ou desatualizado.",
            ["fonte", "resultado"],
            registry=self.registro,
        )
        self.fonte = Histogram(
            "series_bcb_fonte_duracao_segundos",
            "Duração das consultas às fontes do Banco Central.",
            ["fonte"],
            buckets=_FAIXAS_FONTE_S,
            registry=self.registro,
        )

    def observar_fonte(self, fonte: str, segundos: float) -> None:
        self.fonte.labels(fonte=fonte).observe(segundos)

    def registrar_pedido(
        self, rota: str, status: int, tipo_erro: str | None, caches: tuple[tuple[str, str], ...]
    ) -> None:
        self.pedidos.labels(rota=rota, status=str(status)).inc()
        if tipo_erro:
            self.erros.labels(tipo=tipo_erro).inc()
        for fonte, resultado in caches:
            self.cache.labels(fonte=fonte, resultado=resultado).inc()

    def exportar(self) -> tuple[bytes, str]:
        return generate_latest(self.registro), CONTENT_TYPE_LATEST
