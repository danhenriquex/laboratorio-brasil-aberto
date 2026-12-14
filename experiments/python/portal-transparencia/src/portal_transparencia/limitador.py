"""Limitador de consultas à fonte: janela deslizante de 60 s com duas classes (research.md, R7; FR-013, FR-018).

- No máximo N consultas em **qualquer** janela de 60 s. N é `limite_por_minuto` de dia e
  `limite_madrugada_por_minuto` da 0h às 5h59 em `America/Sao_Paulo`.
- Duas classes: `interativa` (pedidos de um mês) e `tarefa` (séries). A tarefa só usa até floor(N × fração) da
  janela, e só sai quando nenhuma interativa espera: a sobra fica reservada para quem está esperando a resposta.
- Cada classe tem a sua fila, em ordem de chegada. Quem espera dorme até a próxima mudança que pode liberá-lo (uma
  consulta sai da janela ou o limite do horário muda), pelo relógio do serviço, o que deixa o tempo ser simulado
  nos testes.
- Com prazo, quem não vai conseguir sair a tempo desiste já, com `ServicoNoLimite` e um `Retry-After`, sem gastar
  vaga (FR-018). Quem é cancelado sai da fila sem gastar vaga.
"""

from __future__ import annotations

import math
from collections import deque
from datetime import datetime, timedelta
from typing import Protocol

from portal_transparencia.config import Configuracao
from portal_transparencia.erros import ServicoNoLimite

JANELA_S = 60.0
INTERATIVA, TAREFA = "interativa", "tarefa"
MADRUGADA = range(0, 6)  # 0h às 5h59, horário de São Paulo


class Observador(Protocol):
    def espera(self, classe: str, segundos: float) -> None: ...


class Limitador:
    def __init__(self, config: Configuracao, relogio, observador: Observador | None = None) -> None:
        self._config = config
        self._relogio = relogio
        self._observador = observador
        self._janela: deque[tuple[float, str]] = deque()  # (instante monotônico, classe), em ordem
        self._filas: dict[str, list[object]] = {INTERATIVA: [], TAREFA: []}

    # --- consulta ---

    def limite_agora(self) -> int:
        if self._relogio.agora_sp().hour in MADRUGADA:
            return self._config.limite_madrugada_por_minuto
        return self._config.limite_por_minuto

    def cota_de_tarefas(self, limite: int) -> int:
        return max(1, math.floor(limite * self._config.fracao_tarefas))

    def consultas_ultimo_minuto(self) -> int:
        self._limpar(self._relogio.monotonic())
        return len(self._janela)

    # --- espera ---

    async def aguardar(self, classe: str, limite: float | None) -> None:
        """Espera a vez de uma consulta da classe e a registra na janela. `limite` é um instante monotônico."""
        if classe not in self._filas:
            raise ValueError(f"classe desconhecida: {classe}")
        fila = self._filas[classe]
        senha = object()
        fila.append(senha)
        inicio = self._relogio.monotonic()
        try:
            while True:
                agora = self._relogio.monotonic()
                self._limpar(agora)
                espera = self._espera(classe, fila.index(senha), agora)
                if espera == 0 and self._e_a_vez(classe, senha):
                    self._janela.append((agora, classe))
                    if self._observador is not None:
                        self._observador.espera(classe, agora - inicio)
                    return
                if limite is not None and agora + espera > limite:
                    raise ServicoNoLimite(
                        "o serviço está no limite de consultas à fonte e o pedido não sairia dentro do prazo",
                        retry_after=max(1, math.ceil(espera)),
                    )
                # espera 0 sem ser a vez: quem está na frente sai já; só cede a vez
                await self._relogio.dormir(espera)
        finally:
            fila.remove(senha)

    def _e_a_vez(self, classe: str, senha: object) -> bool:
        if self._filas[classe][0] is not senha:
            return False
        return classe == INTERATIVA or not self._filas[INTERATIVA]  # a tarefa só sai sem interativa esperando

    def _limpar(self, agora: float) -> None:
        while self._janela and self._janela[0][0] <= agora - JANELA_S:
            self._janela.popleft()

    def _espera(self, classe: str, posicao: int, agora: float) -> float:
        """Segundos até haver vaga para quem está na `posicao` da fila da classe (0 se já há)."""
        limite = self.limite_agora()
        instantes = [t for t, _ in self._janela]
        if classe == INTERATIVA:
            espera = _ate_caber(instantes, limite, posicao, agora)
        else:
            na_frente = posicao + len(self._filas[INTERATIVA])
            de_tarefas = [t for t, c in self._janela if c == TAREFA]
            espera = max(
                _ate_caber(instantes, limite, na_frente, agora),
                _ate_caber(de_tarefas, self.cota_de_tarefas(limite), posicao, agora),
            )
        if espera > 0:
            espera = min(espera, self._ate_mudar_o_limite())
        return espera

    def _ate_mudar_o_limite(self) -> float:
        """Segundos até a próxima virada de horário (0h ou 6h em São Paulo), se os dois limites forem diferentes."""
        if self._config.limite_por_minuto == self._config.limite_madrugada_por_minuto:
            return math.inf
        agora_sp: datetime = self._relogio.agora_sp()
        meia_noite = agora_sp.replace(hour=0, minute=0, second=0, microsecond=0)
        viradas = [meia_noite + timedelta(hours=6), meia_noite + timedelta(days=1)]
        proxima = min(v for v in viradas if v > agora_sp)
        return (proxima - agora_sp).total_seconds()


def _ate_caber(instantes: list[float], limite: int, na_frente: int, agora: float) -> float:
    """Segundos até a janela ter vaga para mais `na_frente` + 1 consultas, com no máximo `limite` nela."""
    indice = len(instantes) - limite + na_frente
    if indice < 0:
        return 0.0
    if indice < len(instantes):
        return max(0.0, instantes[indice] + JANELA_S - agora)
    return JANELA_S  # quem está na frente ainda vai ocupar vagas: estimativa de uma janela
