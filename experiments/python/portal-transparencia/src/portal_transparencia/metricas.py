"""Métricas no formato do Prometheus, com os nomes do R16. Adaptado do E3.

Nenhum rótulo leva código IBGE, mês ou id de tarefa: só rota (o modelo), status, tipo de erro, recurso, resultado,
classe, motivo e estado, todos de conjunto pequeno e fechado.
"""

from __future__ import annotations

from collections.abc import Callable

from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Gauge, Histogram, generate_latest

_FAIXAS_FONTE_S = (0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 15.0)
_FAIXAS_ESPERA_S = (0.0, 0.1, 0.5, 1.0, 5.0, 10.0, 30.0, 60.0, 120.0, 300.0)
_FAIXAS_TAREFA_S = (1.0, 5.0, 15.0, 30.0, 60.0, 120.0, 300.0, 600.0, 1200.0, 1800.0)


class Metricas:
    """Um registro por app, para os testes não compartilharem contadores."""

    def __init__(self) -> None:
        self.registro = CollectorRegistry()
        r = self.registro
        self.pedidos = Counter(
            "transparencia_pedidos", "Pedidos atendidos, por modelo de rota e status.", ["rota", "status"], registry=r
        )
        self.erros = Counter("transparencia_erros", "Erros devolvidos, por tipo de problema.", ["tipo"], registry=r)
        self.cache = Counter(
            "transparencia_cache",
            "Uso da cópia guardada, por recurso: acerto, falta ou desatualizado.",
            ["recurso", "resultado"],
            registry=r,
        )
        self.consultas = Counter(
            "transparencia_fonte_consultas",
            "Consultas ao Portal da Transparência, por recurso e resultado (ok ou o motivo da falha).",
            ["recurso", "resultado"],
            registry=r,
        )
        self.duracao_fonte = Histogram(
            "transparencia_fonte_duracao_segundos",
            "Duração das consultas ao Portal da Transparência.",
            ["recurso"],
            buckets=_FAIXAS_FONTE_S,
            registry=r,
        )
        self.espera = Histogram(
            "transparencia_fila_espera_segundos",
            "Espera de cada consulta no limitador, por classe (interativa ou tarefa).",
            ["classe"],
            buckets=_FAIXAS_ESPERA_S,
            registry=r,
        )
        self.novas_tentativas = Counter(
            "transparencia_novas_tentativas", "Novas tentativas de consulta, por motivo.", ["motivo"], registry=r
        )
        self.ultimo_minuto = Gauge(
            "transparencia_consultas_ultimo_minuto", "Consultas à fonte na janela de 60 s do limitador.", registry=r
        )
        self.tarefas = Gauge("transparencia_tarefas", "Tarefas guardadas, por estado.", ["estado"], registry=r)
        self.duracao_tarefa = Histogram(
            "transparencia_tarefa_duracao_segundos",
            "Duração das tarefas concluídas ou falhas, do início da execução ao fim.",
            buckets=_FAIXAS_TAREFA_S,
            registry=r,
        )

    # --- ganchos dos componentes ---

    def ligar_janela(self, consultas_ultimo_minuto: Callable[[], int]) -> None:
        self.ultimo_minuto.set_function(consultas_ultimo_minuto)

    def registrar_pedido(self, rota: str, status: int, tipo_erro: str | None) -> None:
        self.pedidos.labels(rota=rota, status=str(status)).inc()
        if tipo_erro:
            self.erros.labels(tipo=tipo_erro).inc()

    def registrar_cache(self, recurso: str, resultado: str) -> None:
        self.cache.labels(recurso=recurso, resultado=resultado).inc()

    def registrar_consulta(self, recurso: str, resultado: str, segundos: float) -> None:
        self.consultas.labels(recurso=recurso, resultado=resultado).inc()
        self.duracao_fonte.labels(recurso=recurso).observe(segundos)

    def registrar_espera(self, classe: str, segundos: float) -> None:
        self.espera.labels(classe=classe).observe(segundos)

    def registrar_nova_tentativa(self, motivo: str) -> None:
        self.novas_tentativas.labels(motivo=motivo).inc()

    def registrar_tarefas(self, contagem: dict[str, int]) -> None:
        for estado, quantidade in contagem.items():
            self.tarefas.labels(estado=estado).set(quantidade)

    def registrar_tarefa_terminada(self, segundos: float) -> None:
        self.duracao_tarefa.observe(segundos)

    def exportar(self) -> tuple[bytes, str]:
        return generate_latest(self.registro), CONTENT_TYPE_LATEST
