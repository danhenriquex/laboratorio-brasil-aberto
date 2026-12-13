package io.github.danhenriquex.brasilaberto.simulador.dominio;

import io.github.danhenriquex.brasilaberto.simulador.apoio.Invariantes;
import io.github.danhenriquex.brasilaberto.simulador.apoio.Simulacoes;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.Periodo;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.Sistema;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.TaxaInformada;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.Tomador;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.random.RandomGenerator;
import java.util.random.RandomGeneratorFactory;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.JsonNode;

/**
 * Propriedades para entradas geradas (SC-004): o saldo final é zero, a amortização total é o valor financiado
 * mais os juros incorporados, e cada total é a soma da sua coluna. Semente e quantidade fixas, para o teste ser
 * reprodutível.
 */
class PropriedadesTest {

    static final long SEMENTE = 20261213L;
    static final int CASOS = 2000;

    @Test
    void invariantesEm2000EntradasComSemente20261213() {
        RandomGenerator aleatorio = RandomGeneratorFactory.of("L64X128MixRandom").create(SEMENTE);
        for (int n = 0; n < CASOS; n++) {
            Pedido pedido = gerar(aleatorio);
            JsonNode dados = Simulacoes.dados(pedido);
            try {
                Invariantes.verificar(dados);
            } catch (AssertionError erro) {
                throw new AssertionError("caso " + n + ": " + pedido, erro);
            }
        }
    }

    static Pedido gerar(RandomGenerator r) {
        // valores de 100.00 a 100000000.00, mais concentrados nos pequenos (escala logarítmica)
        long centavos = (long) Math.pow(10, 4 + r.nextDouble() * 6);
        BigDecimal valor = BigDecimal.valueOf(centavos, 2);
        int prazo = r.nextInt(10) == 0 ? 1 + r.nextInt(600) : 1 + r.nextInt(120);
        BigDecimal taxa = BigDecimal.valueOf(r.nextInt(30_000_001), 6); // 0 a 30% a.m., 6 casas
        Sistema sistema = r.nextBoolean() ? Sistema.SAC : Sistema.PRICE;
        LocalDate data = LocalDate.of(2024, 1, 1).plusDays(r.nextInt(1000));
        return new Pedido(valor, prazo, sistema, data, new TaxaInformada(taxa, Periodo.MENSAL), Tomador.PESSOA_FISICA,
                null, null, List.of(), null, List.of());
    }
}
