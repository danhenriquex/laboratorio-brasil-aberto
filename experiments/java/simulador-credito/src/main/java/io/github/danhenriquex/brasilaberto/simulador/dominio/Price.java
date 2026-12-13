package io.github.danhenriquex.brasilaberto.simulador.dominio;

import java.math.BigDecimal;
import java.math.RoundingMode;

/**
 * Price: prestação constante {@code round(S·i / (1 − (1+i)^−n))}, ou {@code round(S/n)} com taxa zero; a
 * amortização é a prestação menos os juros (R4).
 */
public final class Price implements SistemaAmortizacao {

    @Override
    public BigDecimal valorReferencia(BigDecimal saldo, BigDecimal taxaMensal, int parcelasRestantes) {
        if (taxaMensal.signum() == 0) {
            return saldo.divide(BigDecimal.valueOf(parcelasRestantes), 2, RoundingMode.HALF_UP);
        }
        BigDecimal fator = BigDecimal.ONE.subtract(Matematica.potencia(BigDecimal.ONE.add(taxaMensal), -parcelasRestantes), Matematica.MC);
        return Dinheiro.arredondar(saldo.multiply(taxaMensal, Matematica.MC).divide(fator, Matematica.MC));
    }

    @Override
    public BigDecimal amortizacao(BigDecimal valorReferencia, BigDecimal juros) {
        return valorReferencia.subtract(juros);
    }
}
