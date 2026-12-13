package io.github.danhenriquex.brasilaberto.simulador.apoio;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.function.LongSupplier;

/** Relógio de parede e relógio monotônico controlados pelo teste. "Hoje" em São Paulo é 2026-12-13. */
public final class RelogioFalso extends Clock implements LongSupplier {

    public static final Instant INICIO = Instant.parse("2026-12-13T15:00:00.123Z");

    private Instant agora = INICIO;
    private long nanos = 1_000_000_000_000L;

    /** Volta ao início (o contexto do Spring, e com ele este relógio, é compartilhado entre as classes de teste). */
    public void reiniciar() {
        agora = INICIO;
        nanos = 1_000_000_000_000L;
    }

    public void avancar(Duration duracao) {
        agora = agora.plus(duracao);
        nanos += duracao.toNanos();
    }

    public void avancarSegundos(long segundos) {
        avancar(Duration.ofSeconds(segundos));
    }

    @Override
    public Instant instant() {
        return agora;
    }

    @Override
    public long getAsLong() {
        return nanos;
    }

    @Override
    public ZoneId getZone() {
        return ZoneOffset.UTC;
    }

    @Override
    public Clock withZone(ZoneId zone) {
        return Clock.fixed(agora, zone);
    }
}
