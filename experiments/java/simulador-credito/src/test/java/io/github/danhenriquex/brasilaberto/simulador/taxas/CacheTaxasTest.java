package io.github.danhenriquex.brasilaberto.simulador.taxas;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.github.danhenriquex.brasilaberto.simulador.apoio.RelogioFalso;
import io.github.danhenriquex.brasilaberto.simulador.erros.EntradaInvalida;
import io.github.danhenriquex.brasilaberto.simulador.erros.FonteIndisponivel;
import io.github.danhenriquex.brasilaberto.simulador.erros.FonteLenta;
import io.github.danhenriquex.brasilaberto.simulador.erros.RespostaInesperadaDaFonte;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

/** A cópia guardada das taxas de referência, adaptada do CacheComValidadeTest do E4 (T040, R7). */
class CacheTaxasTest {

    private final RelogioFalso relogio = new RelogioFalso();
    private final CacheTaxas cache = new CacheTaxas(relogio, relogio, Duration.ofHours(1));

    /** Consulta falsa que conta as chamadas e pode demorar ou falhar. */
    static final class BuscarFalso implements Supplier<String> {
        final AtomicInteger chamadas = new AtomicInteger();
        volatile RuntimeException erro;
        volatile String valor = "taxa-1";
        volatile long esperaMs;

        @Override
        public String get() {
            chamadas.incrementAndGet();
            if (esperaMs > 0) {
                try {
                    Thread.sleep(esperaMs);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            }
            if (erro != null) {
                throw erro;
            }
            return valor;
        }
    }

    @Test
    void copiaValidaAtendeSemConsultar() {
        var buscar = new BuscarFalso();
        var primeira = cache.obter("selic", buscar);
        relogio.avancar(Duration.ofMinutes(59));
        var segunda = cache.obter("selic", buscar);
        assertThat(buscar.chamadas).hasValue(1);
        assertThat(primeira.resultado()).isEqualTo("falta");
        assertThat(segunda.resultado()).isEqualTo("acerto");
        assertThat(segunda.dados()).isEqualTo("taxa-1");
        assertThat(segunda.coletadoEm()).isEqualTo(primeira.coletadoEm()).isEqualTo(RelogioFalso.INICIO);
        assertThat(segunda.desatualizado()).isFalse();
    }

    @Test
    void copiaVencidaEhSubstituida() {
        var buscar = new BuscarFalso();
        var primeira = cache.obter("selic", buscar);
        relogio.avancar(Duration.ofMinutes(61));
        buscar.valor = "taxa-2";
        var segunda = cache.obter("selic", buscar);
        assertThat(buscar.chamadas).hasValue(2);
        assertThat(segunda.dados()).isEqualTo("taxa-2");
        assertThat(segunda.resultado()).isEqualTo("falta");
        assertThat(segunda.coletadoEm()).isAfter(primeira.coletadoEm());
    }

    @ParameterizedTest
    @ValueSource(strings = {"indisponivel", "lenta", "inesperada"})
    void copiaVencidaEhServidaComoDesatualizadaQuandoOE2Falha(String tipo) {
        var buscar = new BuscarFalso();
        var primeira = cache.obter("selic", buscar);
        relogio.avancar(Duration.ofHours(2));
        buscar.erro = switch (tipo) {
            case "indisponivel" -> new FonteIndisponivel("x");
            case "lenta" -> new FonteLenta("x");
            default -> new RespostaInesperadaDaFonte("x");
        };
        var segunda = cache.obter("selic", buscar);
        var terceira = cache.obter("selic", buscar); // continua vencida: tenta o E2 de novo
        assertThat(segunda.desatualizado()).isTrue();
        assertThat(segunda.resultado()).isEqualTo("desatualizado");
        assertThat(segunda.dados()).isEqualTo("taxa-1");
        assertThat(segunda.coletadoEm()).isEqualTo(primeira.coletadoEm());
        assertThat(terceira.desatualizado()).isTrue();
        assertThat(buscar.chamadas).hasValue(3);
    }

    @Test
    void erroQueNaoEhDaFonteNaoServeCopiaVencida() {
        var buscar = new BuscarFalso();
        cache.obter("selic", buscar);
        relogio.avancar(Duration.ofHours(2));
        buscar.erro = new EntradaInvalida("taxa", "x");
        assertThatThrownBy(() -> cache.obter("selic", buscar)).isInstanceOf(EntradaInvalida.class);
    }

    @Test
    void erroSemCopiaPropagaENadaEhGuardado() {
        var buscar = new BuscarFalso();
        buscar.erro = new FonteLenta("lenta");
        assertThatThrownBy(() -> cache.obter("selic", buscar)).isInstanceOf(FonteLenta.class);
        buscar.erro = null;
        var depois = cache.obter("selic", buscar);
        assertThat(depois.resultado()).isEqualTo("falta");
        assertThat(buscar.chamadas).hasValue(2);
    }

    @Test
    void pedidosSimultaneosFazemUmaConsultaSo() throws Exception {
        var buscar = new BuscarFalso();
        buscar.esperaMs = 300;
        var resultados = simultaneos(10, () -> cache.obter("serie:20749", buscar).dados());
        assertThat(buscar.chamadas).hasValue(1);
        for (Future<String> r : resultados) {
            assertThat(r.get()).isEqualTo("taxa-1");
        }
    }

    @Test
    void pedidosSimultaneosRecebemOMesmoErro() throws Exception {
        var buscar = new BuscarFalso();
        buscar.esperaMs = 300;
        var erro = new FonteIndisponivel("fora");
        buscar.erro = erro;
        var resultados = simultaneos(10, () -> {
            try {
                cache.obter("serie:20749", buscar);
                return null;
            } catch (RuntimeException e) {
                return e;
            }
        });
        assertThat(buscar.chamadas).hasValue(1);
        for (Future<RuntimeException> r : resultados) {
            assertThat(r.get()).isSameAs(erro);
        }
    }

    @Test
    void chavesDiferentesNaoSeBloqueiam() throws Exception {
        var lenta = new BuscarFalso();
        lenta.esperaMs = 2_000;
        var rapida = new BuscarFalso();
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            var demorada = executor.submit(() -> cache.obter("serie:20772", lenta));
            Thread.sleep(100);
            long inicio = System.nanoTime();
            cache.obter("serie:20749", rapida);
            assertThat(Duration.ofNanos(System.nanoTime() - inicio)).isLessThan(Duration.ofMillis(1_000));
            assertThat(demorada.isDone()).isFalse();
            demorada.get();
        }
    }

    private static <T> List<Future<T>> simultaneos(int n, java.util.concurrent.Callable<T> tarefa) throws Exception {
        var largada = new CountDownLatch(1);
        List<Future<T>> futuros = new ArrayList<>();
        try (var executor = Executors.newFixedThreadPool(n)) {
            for (int i = 0; i < n; i++) {
                futuros.add(executor.submit(() -> {
                    largada.await();
                    return tarefa.call();
                }));
            }
            largada.countDown();
            for (Future<T> f : futuros) {
                f.get();
            }
        }
        return futuros;
    }
}
