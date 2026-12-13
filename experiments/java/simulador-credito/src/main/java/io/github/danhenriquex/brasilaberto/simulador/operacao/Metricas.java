package io.github.danhenriquex.brasilaberto.simulador.operacao;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

/**
 * Métricas com os nomes do contrato ({@code GET /metrics}), adaptadas do E4. As durações são DistributionSummary
 * sem unidade base: um Timer acrescentaria o sufixo "_seconds", e o nome exposto deixaria de ser o do contrato.
 */
@Component
public class Metricas {

    private static final double[] FAIXAS_SERIES_S = {0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 12};
    private static final double[] FAIXAS_CALCULO_S = {0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1};

    private final MeterRegistry registro;

    public Metricas(MeterRegistry registro) {
        this.registro = registro;
    }

    public void observarSeries(double segundos) {
        DistributionSummary.builder("simulador_credito.series.duracao.segundos")
                .description("Duração das consultas ao serviço de séries (E2).")
                .serviceLevelObjectives(FAIXAS_SERIES_S)
                .register(registro)
                .record(segundos);
    }

    public void observarCalculo(String rota, double segundos) {
        DistributionSummary.builder("simulador_credito.calculo.segundos")
                .description("Tempo de cálculo da simulação, sem a consulta ao E2.")
                .tag("rota", rota)
                .serviceLevelObjectives(FAIXAS_CALCULO_S)
                .register(registro)
                .record(segundos);
    }

    public void registrarCache(String chave, String resultado) {
        Counter.builder("simulador_credito.cache").description("Uso da cópia guardada das taxas de referência.")
                .tag("chave", chave).tag("resultado", resultado).register(registro).increment();
    }

    public void registrarPedido(String rota, int status, String tipoErro) {
        Counter.builder("simulador_credito.pedidos").description("Pedidos atendidos, por modelo de rota e status.")
                .tag("rota", rota).tag("status", String.valueOf(status)).register(registro).increment();
        if (tipoErro != null) {
            Counter.builder("simulador_credito.erros").description("Erros devolvidos, por tipo de problema.")
                    .tag("tipo", tipoErro).register(registro).increment();
        }
    }
}
