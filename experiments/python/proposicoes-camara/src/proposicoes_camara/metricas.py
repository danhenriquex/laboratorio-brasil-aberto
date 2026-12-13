"""Métricas no formato do Prometheus, com os nomes do contrato (research.md, R15). Adaptado do E2."""

from __future__ import annotations

from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Histogram, generate_latest

_FAIXAS_FONTE_S = (0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 15.0)
_FAIXAS_CONSULTAS = (0, 1, 2, 3, 4, 5, 8)


class Metricas:
    """Um registro por app, para os testes não compartilharem contadores."""

    def __init__(self) -> None:
        self.registro = CollectorRegistry()
        self.pedidos = Counter(
            "proposicoes_camara_pedidos",
            "Pedidos atendidos, por modelo de rota e status.",
            ["rota", "status"],
            registry=self.registro,
        )
        self.erros = Counter(
            "proposicoes_camara_erros", "Erros devolvidos, por tipo de problema.", ["tipo"], registry=self.registro
        )
        self.cache = Counter(
            "proposicoes_camara_cache",
            "Uso da cópia guardada, por recurso: acerto, falta ou desatualizado.",
            ["recurso", "resultado"],
            registry=self.registro,
        )
        self.fonte = Histogram(
            "proposicoes_camara_fonte_duracao_segundos",
            "Duração das consultas à Câmara.",
            ["recurso"],
            buckets=_FAIXAS_FONTE_S,
            registry=self.registro,
        )
        self.consultas = Histogram(
            "proposicoes_camara_consultas_por_pedido",
            "Consultas à Câmara feitas por pedido.",
            buckets=_FAIXAS_CONSULTAS,
            registry=self.registro,
        )

    def observar_fonte(self, recurso: str, segundos: float) -> None:
        self.fonte.labels(recurso=recurso).observe(segundos)

    def registrar_pedido(
        self, rota: str, status: int, tipo_erro: str | None, caches: tuple[tuple[str, str], ...], consultas: int
    ) -> None:
        self.pedidos.labels(rota=rota, status=str(status)).inc()
        if tipo_erro:
            self.erros.labels(tipo=tipo_erro).inc()
        for recurso, resultado in caches:
            self.cache.labels(recurso=recurso, resultado=resultado).inc()
        self.consultas.observe(consultas)

    def exportar(self) -> tuple[bytes, str]:
        return generate_latest(self.registro), CONTENT_TYPE_LATEST
