package io.github.danhenriquex.brasilaberto.simulador.dominio;

import java.math.BigDecimal;

/** Conversão de taxas por equivalência composta (R6), com frações (0.01 = 1%) e 34 dígitos. */
public final class Taxas {

    private Taxas() {}

    /** {@code (1 + anual)^(1/12) − 1}. */
    public static BigDecimal mensalDeAnual(BigDecimal anual) {
        return Matematica.raiz(BigDecimal.ONE.add(anual), 12).subtract(BigDecimal.ONE, Matematica.MC);
    }

    /** {@code (1 + mensal)^12 − 1}. */
    public static BigDecimal anualDeMensal(BigDecimal mensal) {
        return Matematica.potencia(BigDecimal.ONE.add(mensal), 12).subtract(BigDecimal.ONE, Matematica.MC);
    }
}
