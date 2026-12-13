package io.github.danhenriquex.brasilaberto.simulador.dominio;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.lang.reflect.Method;
import java.math.BigDecimal;
import java.util.Arrays;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

/** Dinheiro, percentual e matemática em BigDecimal (R3, T009). */
class NumerosTest {

    @ParameterizedTest
    @ValueSource(strings = {"100000.00", "100000", "0.1", "1.5", "0"})
    void dinheiroAceito(String texto) {
        assertThat(Dinheiro.ler(texto).scale()).isEqualTo(2);
    }

    @ParameterizedTest
    @ValueSource(strings = {"1.005", "abc", "", "1e3", "-0.001", "1,50", " 1.00", "1234567890123.00"})
    void dinheiroRecusado(String texto) {
        assertThatThrownBy(() -> Dinheiro.ler(texto)).isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void dinheiroDeNumeroJsonPeloTexto() {
        assertThat(Dinheiro.ler(new BigDecimal("0.1"))).isEqualByComparingTo("0.10").hasToString("0.10");
        assertThat(Dinheiro.ler(new BigDecimal("100000.5"))).hasToString("100000.50");
        assertThatThrownBy(() -> Dinheiro.ler(new BigDecimal("0.001"))).isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void arredondamentoComercial() {
        assertThat(Dinheiro.arredondar(new BigDecimal("0.005"))).hasToString("0.01");
        assertThat(Dinheiro.arredondar(new BigDecimal("0.004999"))).hasToString("0.00");
        assertThat(Dinheiro.arredondar(new BigDecimal("-0.005"))).hasToString("-0.01");
        assertThat(Dinheiro.formatar(new BigDecimal("12"))).isEqualTo("12.00");
    }

    @Test
    void percentual() {
        assertThat(Percentual.ler("1.99")).isEqualByComparingTo("1.99");
        assertThat(Percentual.ler("1.000001")).isEqualByComparingTo("1.000001");
        assertThatThrownBy(() -> Percentual.ler("1.0000001")).isInstanceOf(IllegalArgumentException.class);
        assertThat(Percentual.formatar(new BigDecimal("1.99"))).isEqualTo("1.990000");
        assertThat(Percentual.formatarFracao(new BigDecimal("0.0199"))).isEqualTo("1.990000");
        // meio para o par na exibição
        assertThat(Percentual.formatar(new BigDecimal("0.0000005"))).isEqualTo("0.000000");
        assertThat(Percentual.formatar(new BigDecimal("0.0000015"))).isEqualTo("0.000002");
    }

    @Test
    void raizDozeDe112() {
        // conferido com o decimal do Python: (1.12) ** (1/12)
        assertThat(Matematica.raiz(new BigDecimal("1.12"), 12).toPlainString()).startsWith("1.00948879293458297412635506919");
        assertThat(Taxas.mensalDeAnual(new BigDecimal("0.12")).toPlainString()).startsWith("0.00948879293458297412635506919");
    }

    @Test
    void raizEPotenciaSaoInversas() {
        for (String x : new String[] {"0.5", "1", "1.01", "2", "13.4", "50", "1000"}) {
            BigDecimal v = new BigDecimal(x);
            BigDecimal ida = Matematica.potencia(Matematica.raiz(v, 12), 12);
            assertThat(ida.subtract(v).abs().divide(v, Matematica.MC)).as(x).isLessThan(new BigDecimal("1e-31"));
        }
    }

    @Test
    void expDeLnVoltaAoValor() {
        for (String x : new String[] {"0.5", "0.999", "1", "1.0001", "2", "7.5", "25", "50"}) {
            BigDecimal v = new BigDecimal(x);
            assertThat(Matematica.exp(Matematica.ln(v)).subtract(v).abs()).as(x).isLessThan(new BigDecimal("1e-30"));
        }
        assertThat(Matematica.ln(BigDecimal.ONE)).isEqualByComparingTo("0");
        assertThat(Matematica.exp(BigDecimal.ONE).toPlainString()).startsWith("2.718281828459045235360287471352");
    }

    @Test
    void potenciaFracionaria() {
        // 1.12 ** (30/365), conferido com o decimal do Python
        BigDecimal v = Matematica.potencia(new BigDecimal("1.12"), new BigDecimal("30").divide(new BigDecimal("365"), Matematica.MC));
        assertThat(v.toPlainString()).startsWith("1.00935820316541351051435634632");
    }

    @Test
    void nenhumMetodoUsaDouble() {
        for (Class<?> classe : new Class<?>[] {Matematica.class, Dinheiro.class, Percentual.class, Taxas.class}) {
            for (Method m : classe.getDeclaredMethods()) {
                assertThat(m.getReturnType()).as(m.toString()).isNotIn(double.class, Double.class, float.class);
                assertThat(Arrays.asList(m.getParameterTypes())).as(m.toString()).doesNotContain(double.class, Double.class, float.class);
            }
        }
    }
}
