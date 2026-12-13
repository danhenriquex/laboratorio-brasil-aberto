package io.github.danhenriquex.brasilaberto.simulador.dominio;

import java.math.BigDecimal;
import java.math.RoundingMode;

/** SAC: amortização constante {@code round(S/n)}; a parcela é amortização mais juros (R4). */
public final class Sac implements SistemaAmortizacao {

    @Override
    public BigDecimal valorReferencia(BigDecimal saldo, BigDecimal taxaMensal, int parcelasRestantes) {
        return saldo.divide(BigDecimal.valueOf(parcelasRestantes), 2, RoundingMode.HALF_UP);
    }

    @Override
    public BigDecimal amortizacao(BigDecimal valorReferencia, BigDecimal juros) {
        return valorReferencia;
    }
}
