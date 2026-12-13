package io.github.danhenriquex.brasilaberto.simulador.taxas;

import io.github.danhenriquex.brasilaberto.simulador.erros.ErroDeFonte;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.LongSupplier;
import java.util.function.Supplier;

/**
 * Cópia guardada das taxas de referência (R7), adaptada do {@code CacheComValidade} do E4: validade medida no
 * relógio monotônico, consulta única por chave e cópia vencida quando o E2 falha.
 *
 * <p>Pedidos simultâneos pela mesma chave aguardam a <b>mesma</b> consulta e recebem o mesmo resultado,
 * inclusive a falha (lição da T050 do E1). Erros nunca entram na cópia, e só os erros do E2
 * ({@link ErroDeFonte}) liberam a cópia vencida.
 */
public class CacheTaxas {

    /** O que um pedido recebe; {@code coletadoEm} é quando o E5 consultou o E2. */
    public record Entrada<T>(T dados, Instant coletadoEm, boolean desatualizado, String resultado) {

        Entrada<T> comoAcerto() {
            return new Entrada<>(dados, coletadoEm, false, "acerto");
        }
    }

    private record Guardada(Object dados, Instant coletadoEm, long expiraEmNanos) {}

    private final Clock relogio;
    private final LongSupplier monotonico;
    private final long validadeNanos;
    private final ConcurrentHashMap<String, Guardada> guardadas = new ConcurrentHashMap<>();
    private final ConcurrentHashMap<String, CompletableFuture<Entrada<?>>> emAndamento = new ConcurrentHashMap<>();

    public CacheTaxas(Clock relogio, LongSupplier monotonico, Duration validade) {
        this.relogio = relogio;
        this.monotonico = monotonico;
        this.validadeNanos = validade.toNanos();
    }

    private Guardada valida(String chave) {
        Guardada guardada = guardadas.get(chave);
        return guardada != null && monotonico.getAsLong() - guardada.expiraEmNanos() < 0 ? guardada : null;
    }

    @SuppressWarnings("unchecked")
    private static <T> Entrada<T> de(Guardada g, boolean desatualizado, String resultado) {
        return new Entrada<>((T) g.dados(), g.coletadoEm(), desatualizado, resultado);
    }

    @SuppressWarnings("unchecked")
    public <T> Entrada<T> obter(String chave, Supplier<T> buscar) {
        Guardada guardada = valida(chave);
        if (guardada != null) {
            return de(guardada, false, "acerto");
        }

        CompletableFuture<Entrada<?>> nova = new CompletableFuture<>();
        CompletableFuture<Entrada<?>> existente = emAndamento.putIfAbsent(chave, nova);
        boolean iniciou = existente == null;
        CompletableFuture<Entrada<?>> consulta = iniciou ? nova : existente;

        if (iniciou) {
            try {
                Guardada agora = valida(chave); // outra consulta pode ter terminado entre a leitura e o registro
                if (agora != null) {
                    nova.complete(de(agora, false, "acerto"));
                } else {
                    Instant coletadoEm = relogio.instant();
                    T dados = buscar.get();
                    guardadas.put(chave, new Guardada(dados, coletadoEm, monotonico.getAsLong() + validadeNanos));
                    nova.complete(new Entrada<>(dados, coletadoEm, false, "falta"));
                }
            } catch (RuntimeException erro) {
                nova.completeExceptionally(erro);
            } finally {
                emAndamento.remove(chave, nova);
            }
        }

        try {
            Entrada<T> entrada = (Entrada<T>) consulta.join();
            return iniciou ? entrada : entrada.comoAcerto();
        } catch (CompletionException embrulhada) {
            Throwable causa = embrulhada.getCause();
            if (causa instanceof ErroDeFonte) {
                Guardada vencida = guardadas.get(chave);
                if (vencida != null) {
                    return de(vencida, true, "desatualizado");
                }
            }
            if (causa instanceof RuntimeException erro) {
                throw erro;
            }
            throw embrulhada;
        }
    }

    /** Esvazia a cópia guardada (usado pelos testes, que reaproveitam o contexto do Spring). */
    public void limpar() {
        guardadas.clear();
    }
}
