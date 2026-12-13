package io.github.danhenriquex.brasilaberto.simulador.dominio;

import java.math.BigDecimal;

/**
 * O que diferencia o SAC do Price (R4): o valor de referência de um trecho da tabela e a amortização de cada
 * parcela a partir dos juros. Não conhece carência, custos nem pagamentos extras (FR-008).
 */
public interface SistemaAmortizacao {

    /** Valor de referência do trecho: a amortização constante (SAC) ou a prestação constante (Price). */
    BigDecimal valorReferencia(BigDecimal saldo, BigDecimal taxaMensal, int parcelasRestantes);

    /** Amortização de uma parcela que não é a última do trecho. */
    BigDecimal amortizacao(BigDecimal valorReferencia, BigDecimal juros);
}
