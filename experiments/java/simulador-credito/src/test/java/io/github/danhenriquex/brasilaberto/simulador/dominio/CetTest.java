package io.github.danhenriquex.brasilaberto.simulador.dominio;

import static org.assertj.core.api.Assertions.assertThat;

import io.github.danhenriquex.brasilaberto.simulador.apoio.Simulacoes;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.Periodo;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.Sistema;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.TaxaInformada;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.Tomador;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import org.junit.jupiter.api.Test;

/** CET pela Resolução CMN nº 4.881/2020 (R9, T029). Os casos com custos são conferidos no MotorCronogramaTest. */
class CetTest {

    static final BigDecimal LIMITE_PP = new BigDecimal("0.24");

    /**
     * FR-017: sem custos, o CET anual difere da taxa anual equivalente só pelo calendário (dias corridos contra
     * meses). Com prazos múltiplos de 12 meses e taxas de até 3% a.m., a diferença é de no máximo 0,24 p.p. a.a. (medido;
     * ver "Decisões da implementação" no research).
     */
    @Test
    void semCustosOCetFicaAte024PontoDaTaxa() {
        BigDecimal maior = BigDecimal.ZERO;
        String pior = "";
        for (int prazo : new int[] {12, 24, 60, 120, 360}) {
            for (String taxa : new String[] {"0.5", "1", "2", "3"}) {
                for (int dia : new int[] {1, 15, 28}) {
                    for (Sistema sistema : Sistema.values()) {
                        Pedido p = new Pedido(new BigDecimal("100000.00"), prazo, sistema, LocalDate.of(2026, 1, dia),
                                new TaxaInformada(new BigDecimal(taxa), Periodo.MENSAL), Tomador.PESSOA_FISICA, null, null,
                                List.of(), null, List.of());
                        Simulacao s = Simulacoes.simular(p);
                        BigDecimal anual = Percentual.deFracao(Taxas.anualDeMensal(Percentual.paraFracao(new BigDecimal(taxa))));
                        BigDecimal diferenca = s.cet().anualPercentual().subtract(anual).abs();
                        if (diferenca.compareTo(maior) > 0) {
                            maior = diferenca;
                            pior = sistema + " " + prazo + " meses a " + taxa + "% a.m., dia " + dia + ": CET "
                                    + s.cet().anualPercentual() + " contra " + anual;
                        }
                    }
                }
            }
        }
        assertThat(maior).as(pior).isLessThanOrEqualTo(LIMITE_PP);
    }

    @Test
    void taxaZeroSemCustosDaCetZero() {
        Cronograma c = MotorCronograma.calcular(new MotorCronograma.Entrada(new Price(), new BigDecimal("1200.00"), BigDecimal.ZERO,
                12, LocalDate.of(2026, 1, 10), Carencia.NENHUMA, PagamentosExtras.NENHUM, Seguro.NENHUM));
        Cet.Resultado r = Cet.calcular(new BigDecimal("1200.00"), LocalDate.of(2026, 1, 10), c);
        assertThat(r.anualPercentual()).isEqualByComparingTo("0.00");
        assertThat(r.motivo()).isNull();
    }

    @Test
    void valorLiberadoZeroNaoTemSolucao() {
        Cronograma c = MotorCronograma.calcular(new MotorCronograma.Entrada(new Price(), new BigDecimal("1200.00"), new BigDecimal("0.01"),
                12, LocalDate.of(2026, 1, 10), Carencia.NENHUMA, PagamentosExtras.NENHUM, Seguro.NENHUM));
        Cet.Resultado r = Cet.calcular(BigDecimal.ZERO, LocalDate.of(2026, 1, 10), c);
        assertThat(r.anual()).isNull();
        assertThat(r.mensalEquivalente()).isNull();
        assertThat(r.motivo()).contains("valor liberado");
    }

    @Test
    void cetAcimaDoTetoNaoTemSolucao() {
        // liberado quase nada contra pagamentos grandes: a taxa passaria de 100.000% a.a.
        Cronograma c = MotorCronograma.calcular(new MotorCronograma.Entrada(new Price(), new BigDecimal("100000.00"), new BigDecimal("0.30"),
                2, LocalDate.of(2026, 1, 10), Carencia.NENHUMA, PagamentosExtras.NENHUM, Seguro.NENHUM));
        Cet.Resultado r = Cet.calcular(new BigDecimal("1.00"), LocalDate.of(2026, 1, 10), c);
        assertThat(r.anual()).isNull();
        assertThat(r.motivo()).contains("100.000%");
    }

    @Test
    void cetComDuasCasasMeioParaOPar() {
        Cet.Resultado r = new Cet.Resultado(new BigDecimal("0.12345"), BigDecimal.ZERO, null);
        assertThat(r.anualPercentual()).hasToString("12.34");
        assertThat(new Cet.Resultado(new BigDecimal("0.12355"), BigDecimal.ZERO, null).anualPercentual()).hasToString("12.36");
    }
}
