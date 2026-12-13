package io.github.danhenriquex.brasilaberto.simulador.dominio;

import io.github.danhenriquex.brasilaberto.simulador.dominio.Cronograma.Linha;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.HashMap;
import java.util.Map;
import java.util.TreeMap;

/**
 * CET pela Resolução CMN nº 4.881/2020, art. 4º (R9): a taxa anual que iguala o valor liberado (FC₀) aos
 * pagamentos, cada um descontado por {@code (1+CET)^(dias/365)}. Resolvido por bisseção em BigDecimal.
 *
 * <p>Para não calcular uma potência fracionária por pagamento a cada passo, o fator de um dia
 * {@code q = (1+x)^(−1/365)} é calculado uma vez por passo, e o desconto de cada data sai do anterior
 * multiplicado por {@code q} elevado ao intervalo em dias.
 */
public final class Cet {

    public static final String NORMA = "Resolução CMN nº 4.881/2020, art. 4º";
    private static final BigDecimal DIAS_ANO = BigDecimal.valueOf(365);
    private static final BigDecimal TOLERANCIA = new BigDecimal("1e-14");
    private static final BigDecimal TETO = BigDecimal.valueOf(1000); // 100.000% a.a.

    /** {@code anual} e {@code mensalEquivalente} como frações; nulos com {@code motivo} quando não há solução (FR-018). */
    public record Resultado(BigDecimal anual, BigDecimal mensalEquivalente, String motivo) {

        public BigDecimal anualPercentual() {
            return anual == null ? null : Percentual.deFracao(anual).setScale(2, RoundingMode.HALF_EVEN);
        }
    }

    private Cet() {}

    public static Resultado calcular(BigDecimal valorLiberado, LocalDate contratacao, Cronograma cronograma) {
        // pagamentos somados por dia (a parcela e o pagamento extra depois dela vencem na mesma data)
        TreeMap<Long, BigDecimal> fluxo = new TreeMap<>();
        for (Linha l : cronograma.linhas()) {
            long dias = ChronoUnit.DAYS.between(contratacao, l.vencimento());
            fluxo.merge(dias, l.valor().add(l.pagamentoExtraOuZero()), BigDecimal::add);
        }
        if (valorLiberado.signum() <= 0) {
            return new Resultado(null, null, "o valor liberado é zero ou negativo; não há taxa que iguale o fluxo");
        }
        BigDecimal emZero = valorPresente(fluxo, BigDecimal.ZERO).subtract(valorLiberado);
        if (emZero.signum() == 0) {
            return resultado(BigDecimal.ZERO);
        }
        if (emZero.signum() < 0) {
            return new Resultado(null, null, "os pagamentos somam menos que o valor liberado; o CET seria negativo");
        }
        BigDecimal baixo = BigDecimal.ZERO;
        BigDecimal alto = BigDecimal.ONE;
        while (valorPresente(fluxo, alto).compareTo(valorLiberado) > 0) {
            if (alto.compareTo(TETO) >= 0) {
                return new Resultado(null, null, "o CET passa de 100.000% ao ano; o fluxo não tem solução no intervalo calculado");
            }
            baixo = alto;
            alto = alto.multiply(BigDecimal.TWO);
        }
        while (alto.subtract(baixo).compareTo(TOLERANCIA) > 0) {
            BigDecimal meio = baixo.add(alto).divide(BigDecimal.TWO, Matematica.MC);
            if (valorPresente(fluxo, meio).compareTo(valorLiberado) > 0) {
                baixo = meio;
            } else {
                alto = meio;
            }
        }
        return resultado(baixo.add(alto).divide(BigDecimal.TWO, Matematica.MC));
    }

    private static Resultado resultado(BigDecimal anual) {
        return new Resultado(anual, Taxas.mensalDeAnual(anual), null);
    }

    /** Soma dos pagamentos descontados à taxa anual {@code x}. */
    private static BigDecimal valorPresente(TreeMap<Long, BigDecimal> fluxo, BigDecimal x) {
        if (x.signum() == 0) {
            return fluxo.values().stream().reduce(BigDecimal.ZERO, BigDecimal::add);
        }
        BigDecimal q = Matematica.potencia(BigDecimal.ONE.add(x), BigDecimal.ONE.negate().divide(DIAS_ANO, Matematica.MC));
        Map<Long, BigDecimal> potencias = new HashMap<>();
        BigDecimal soma = BigDecimal.ZERO;
        BigDecimal desconto = BigDecimal.ONE;
        long anterior = 0;
        for (Map.Entry<Long, BigDecimal> pagamento : fluxo.entrySet()) {
            long intervalo = pagamento.getKey() - anterior;
            desconto = desconto.multiply(potencias.computeIfAbsent(intervalo, d -> q.pow((int) (long) d, Matematica.MC)), Matematica.MC);
            soma = soma.add(pagamento.getValue().multiply(desconto, Matematica.MC), Matematica.MC);
            anterior = pagamento.getKey();
        }
        return soma;
    }
}
