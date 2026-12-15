"""Métricas no formato do Prometheus, com os nomes do contrato (research.md R14). Adaptado do E6.

Um registro por app, para os testes não compartilharem contadores. Os rótulos nunca levam valores pedidos: a rota é o
modelo (`/v1/empresas/{codigo_cvm}/indicadores`).
"""

from __future__ import annotations

from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Gauge, Histogram, generate_latest

_FAIXAS_PEDIDO_S = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0)
_FAIXAS_ETAPA_S = (0.1, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0, 60.0, 120.0, 300.0, 600.0)


class Metricas:
    def __init__(self) -> None:
        self.registro = CollectorRegistry()
        self.pedidos = Counter(
            "indicadores_cvm_pedidos", "Pedidos atendidos, por modelo de rota e status.", ["rota", "status"],
            registry=self.registro,
        )
        self.erros = Counter(
            "indicadores_cvm_erros", "Respostas de erro, por tipo do problem+json (ADR 0001).", ["tipo"],
            registry=self.registro,
        )
        self.pedido_segundos = Histogram(
            "indicadores_cvm_pedido_segundos", "Duração dos pedidos, por modelo de rota.", ["rota"],
            buckets=_FAIXAS_PEDIDO_S, registry=self.registro,
        )
        self.e2_consultas = Counter(
            "indicadores_cvm_e2_consultas", "Consultas ao serviço do E2: ok, falha, lenta ou inesperada.", ["resultado"],
            registry=self.registro,
        )
        self.e2_copia = Counter(
            "indicadores_cvm_e2_copia", "Uso da cópia do E2: acerto, falta ou vencida_servida.", ["resultado"],
            registry=self.registro,
        )
        self.anos_carregados = Gauge(
            "indicadores_cvm_anos_carregados", "Anos na base atual.", registry=self.registro
        )
        self.cargas = Counter(
            "indicadores_cvm_cargas", "Cargas terminadas, por resultado e forma de transformação.",
            ["resultado", "transformacao"], registry=self.registro,
        )
        self.carga_etapa_segundos = Histogram(
            "indicadores_cvm_carga_etapa_segundos", "Duração de cada etapa das cargas.", ["etapa", "transformacao"],
            buckets=_FAIXAS_ETAPA_S, registry=self.registro,
        )
        self.verificacao_falhas = Gauge(
            "indicadores_cvm_verificacao_falhas", "Falhas de cada verificação na última carga concluída.", ["teste"],
            registry=self.registro,
        )

    def registrar_pedido(self, rota: str, status: int, segundos: float, erro: str | None = None) -> None:
        self.pedidos.labels(rota=rota, status=str(status)).inc()
        if erro is not None:
            self.erros.labels(tipo=erro).inc()
        self.pedido_segundos.labels(rota=rota).observe(segundos)

    def registrar_e2(self, *, consulta: str | None = None, copia: str | None = None) -> None:
        if consulta is not None:
            self.e2_consultas.labels(resultado=consulta).inc()
        if copia is not None:
            self.e2_copia.labels(resultado=copia).inc()

    def registrar_carga(self, carga) -> None:
        """No fim de cada carga: o resultado, o tempo das etapas que rodaram e, se concluída, as verificações."""
        self.cargas.labels(resultado=carga.estado, transformacao=carga.transformacao).inc()
        for etapa, segundos in carga.etapas.items():
            if segundos is not None:
                self.carga_etapa_segundos.labels(
                    etapa=etapa.removesuffix("_s"), transformacao=carga.transformacao
                ).observe(segundos)
        if carga.estado == "concluida":
            self.verificacao_falhas.clear()
            for verificacao in carga.verificacoes:
                self.verificacao_falhas.labels(teste=verificacao.teste).set(verificacao.falhas)

    def exportar(self, anos_carregados: int) -> tuple[bytes, str]:
        self.anos_carregados.set(anos_carregados)
        return generate_latest(self.registro), CONTENT_TYPE_LATEST


class SemMetricas:
    """Quando o componente roda sem a API (testes de unidade, script de medição)."""

    def registrar_e2(self, **_) -> None:
        pass

    def registrar_carga(self, carga) -> None:
        pass
