package io.github.danhenriquex.brasilaberto.simulador.dominio;

import static org.assertj.core.api.Assertions.assertThat;

import io.github.danhenriquex.brasilaberto.simulador.apoio.Simulacoes;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.FormaPagamento;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.IofPedido;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.Periodo;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.Sistema;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.TaxaInformada;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.Tomador;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

/**
 * Alíquotas de IOF por período e tomador (R8, T028). Os valores calculados (diário, adicional, incorporado, teto de
 * 365 dias) são conferidos contra o gerador independente no MotorCronogramaTest.
 */
class IofTest {

    @Test
    void tabelaComOsQuatroPeriodos() {
        assertThat(AliquotasIof.PERIODOS).hasSize(4);
        assertThat(AliquotasIof.PERIODOS).allSatisfy(p -> {
            assertThat(p.norma()).contains("Decreto");
            assertThat(p.verificacao()).isIn("confirmado", "parcial");
        });
        AliquotasIof.Periodo naoOferecido = AliquotasIof.PERIODOS.get(2);
        assertThat(naoOferecido.oferecido()).isFalse();
        assertThat(naoOferecido.inicio()).isEqualTo("2025-05-23");
        assertThat(naoOferecido.fim()).isEqualTo("2025-07-15");
        assertThat(naoOferecido.motivo()).contains("12.466").contains("ADC 96");
    }

    @ParameterizedTest
    @CsvSource({
        "PESSOA_FISICA,2022-01-01,0.0082", "PESSOA_FISICA,2026-12-13,0.0082",
        "PESSOA_JURIDICA,2022-01-01,0.0041", "PESSOA_JURIDICA,2025-05-22,0.0041",
        "PESSOA_JURIDICA,2025-07-16,0.0082", "PESSOA_JURIDICA,2026-12-13,0.0082"})
    void aliquotaPorData(Tomador tomador, LocalDate data, BigDecimal diaria) {
        AliquotasIof.Periodo p = AliquotasIof.vigente(tomador, data).orElseThrow();
        assertThat(p.oferecido()).isTrue();
        assertThat(p.diaria()).isEqualByComparingTo(diaria);
        assertThat(p.adicional()).isEqualByComparingTo("0.38");
        assertThat(AliquotasIof.recusa(tomador, data)).isEmpty();
    }

    @ParameterizedTest
    @CsvSource({"2025-05-23", "2025-06-15", "2025-07-15"})
    void pessoaJuridicaNoPeriodoControversoERecusadaComMotivo(LocalDate data) {
        assertThat(AliquotasIof.recusa(Tomador.PESSOA_JURIDICA, data)).hasValueSatisfying(m -> assertThat(m).contains("não é oferecido"));
        assertThat(AliquotasIof.recusa(Tomador.PESSOA_FISICA, data)).isEmpty();
    }

    @ParameterizedTest
    @CsvSource({"PESSOA_FISICA,2021-12-31", "PESSOA_JURIDICA,2021-12-31", "PESSOA_FISICA,2000-01-01"})
    void antesDe2022ERecusadoComOPeriodoCoberto(Tomador tomador, LocalDate data) {
        assertThat(AliquotasIof.recusa(tomador, data)).hasValueSatisfying(m -> assertThat(m).contains("2022-01-01"));
    }

    @Test
    void isencaoDeclaradaZeraOIofECitaOsArtigos() {
        Pedido p = new Pedido(new BigDecimal("300000.00"), 360, Sistema.SAC, LocalDate.of(2026, 5, 5),
                new TaxaInformada(new BigDecimal("0.75"), Periodo.MENSAL), Tomador.PESSOA_FISICA, new IofPedido(null, true),
                null, List.of(), null, List.of());
        Simulacao.Resultado r = Simulacoes.SIMULADOR.simular(p, "teste");
        Simulacao.IofCalculado iof = r.simulacao().iof();
        assertThat(iof.isento()).isTrue();
        assertThat(iof.isencaoDeclarada()).isTrue();
        assertThat(iof.total()).isEqualByComparingTo("0");
        assertThat(iof.norma()).contains("art. 9º, I").contains("art. 8º, XXVI");
        assertThat(r.meta().premissas()).extracting(Premissas.Premissa::id).contains("iof-isencao-declarada");
        assertThat(r.simulacao().valorFinanciado()).isEqualByComparingTo(r.simulacao().valorDesejado());
    }

    @Test
    void incorporadoFinanciaOIofEAVistaDescontaDoLiberado() {
        Pedido base = new Pedido(new BigDecimal("20000.00"), 24, Sistema.PRICE, LocalDate.of(2026, 3, 10),
                new TaxaInformada(new BigDecimal("1.5"), Periodo.MENSAL), Tomador.PESSOA_FISICA,
                new IofPedido(FormaPagamento.INCORPORADO, false), null, List.of(), null, List.of());
        Simulacao incorporado = Simulacoes.simular(base);
        assertThat(incorporado.valorLiberado()).isEqualByComparingTo("20000.00");
        assertThat(incorporado.valorFinanciado()).isEqualByComparingTo(new BigDecimal("20000.00").add(incorporado.iof().total()));
        // ponto fixo: o IOF sobre o valor financiado é exatamente a diferença
        Simulacao aVista = Simulacoes.simular(new Pedido(base.valor(), base.prazoMeses(), base.sistema(), base.dataContratacao(),
                base.taxa(), base.tomador(), new IofPedido(FormaPagamento.A_VISTA, false), null, List.of(), null, List.of()));
        assertThat(aVista.valorFinanciado()).isEqualByComparingTo("20000.00");
        assertThat(aVista.valorLiberado()).isEqualByComparingTo(new BigDecimal("20000.00").subtract(aVista.iof().total()));
        assertThat(incorporado.iof().total()).isGreaterThan(aVista.iof().total());
    }

    @Test
    void tetoDe365DiasPorParcela() {
        // com 1 parcela vencendo em 400 dias, o IOF diário conta só 365 dias
        Cronograma.Linha linha = MotorCronograma.calcular(new MotorCronograma.Entrada(new Sac(), new BigDecimal("10000.00"),
                BigDecimal.ZERO, 1, LocalDate.of(2026, 1, 1), Carencia.NENHUMA, PagamentosExtras.NENHUM, Seguro.NENHUM)).linhas().getFirst();
        assertThat(linha.vencimento()).isEqualTo("2026-02-01");
        Iof.Partes curta = Iof.sobre(new MotorCronograma.Entrada(new Sac(), new BigDecimal("10000.00"), BigDecimal.ZERO, 1,
                LocalDate.of(2026, 1, 1), Carencia.NENHUMA, PagamentosExtras.NENHUM, Seguro.NENHUM), AliquotasIof.PERIODOS.getFirst());
        // 10000 × 0,0082% × 31 dias = 25,42
        assertThat(curta.diario()).isEqualByComparingTo("25.42");
        assertThat(curta.adicional()).isEqualByComparingTo("38.00");
        Iof.Partes longa = Iof.sobre(new MotorCronograma.Entrada(new Sac(), new BigDecimal("10000.00"), BigDecimal.ZERO, 14,
                LocalDate.of(2026, 1, 1), Carencia.NENHUMA, PagamentosExtras.NENHUM, Seguro.NENHUM), AliquotasIof.PERIODOS.getFirst());
        // nenhuma parcela conta mais que 365 dias: o máximo é 10000 × 0,0082% × 365 = 299,30
        assertThat(longa.diario()).isLessThan(new BigDecimal("299.30"));
    }
}
