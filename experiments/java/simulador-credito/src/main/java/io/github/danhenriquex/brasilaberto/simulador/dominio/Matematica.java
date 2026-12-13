package io.github.danhenriquex.brasilaberto.simulador.dominio;

import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.MathContext;
import java.math.RoundingMode;

/**
 * Raiz, potência, exponencial e logaritmo em {@link BigDecimal}, com 34 dígitos significativos (R3).
 * Nenhum método passa por {@code double}: as contas internas usam 50 dígitos e o resultado é arredondado
 * para {@link #MC}.
 */
public final class Matematica {

    /** 34 dígitos, meio para o par (DECIMAL128). */
    public static final MathContext MC = MathContext.DECIMAL128;

    private static final MathContext INTERNO = new MathContext(50, RoundingMode.HALF_EVEN);
    private static final BigDecimal LIMITE_SERIE = new BigDecimal("0.01");
    private static final BigDecimal EPSILON = new BigDecimal("1e-48");
    private static final BigDecimal DOIS = BigDecimal.TWO;

    private Matematica() {}

    /** Raiz enésima de {@code x > 0} pelo método de Newton. */
    public static BigDecimal raiz(BigDecimal x, int n) {
        if (x.signum() <= 0 || n < 1) {
            throw new ArithmeticException("raiz definida só para x > 0 e n ≥ 1");
        }
        if (n == 1) {
            return x.round(MC);
        }
        BigDecimal enes = BigDecimal.valueOf(n);
        BigDecimal enesMenosUm = BigDecimal.valueOf(n - 1L);
        // Começa acima da raiz (desigualdade de Bernoulli), e o Newton desce de forma monótona.
        BigDecimal y = x.compareTo(BigDecimal.ONE) > 0
                ? BigDecimal.ONE.add(x.subtract(BigDecimal.ONE).divide(enes, INTERNO))
                : BigDecimal.ONE;
        for (int i = 0; i < 1000; i++) {
            BigDecimal proximo = enesMenosUm.multiply(y)
                    .add(x.divide(y.pow(n - 1, INTERNO), INTERNO))
                    .divide(enes, INTERNO);
            if (proximo.subtract(y).abs().compareTo(EPSILON) <= 0) {
                return proximo.round(MC);
            }
            y = proximo;
        }
        throw new ArithmeticException("raiz não convergiu");
    }

    /** Potência inteira (o expoente pode ser negativo). */
    public static BigDecimal potencia(BigDecimal base, int expoente) {
        return base.pow(expoente, INTERNO).round(MC);
    }

    /** Potência com expoente fracionário, para {@code base > 0}: {@code exp(expoente · ln(base))}. */
    public static BigDecimal potencia(BigDecimal base, BigDecimal expoente) {
        return exp(expoente.multiply(lnInterno(base), INTERNO)).round(MC);
    }

    public static BigDecimal ln(BigDecimal x) {
        return lnInterno(x).round(MC);
    }

    /**
     * Logaritmo natural: tira raízes quadradas até {@code x} ficar perto de 1 e soma a série de
     * {@code 2·atanh((x−1)/(x+1))}; cada raiz dobra o resultado no fim.
     */
    private static BigDecimal lnInterno(BigDecimal x) {
        if (x.signum() <= 0) {
            throw new ArithmeticException("ln definido só para x > 0");
        }
        int raizes = 0;
        BigDecimal y = x;
        while (y.subtract(BigDecimal.ONE).abs().compareTo(LIMITE_SERIE) > 0) {
            y = y.sqrt(INTERNO);
            raizes++;
        }
        BigDecimal z = y.subtract(BigDecimal.ONE).divide(y.add(BigDecimal.ONE), INTERNO);
        BigDecimal z2 = z.multiply(z, INTERNO);
        BigDecimal termo = z;
        BigDecimal soma = BigDecimal.ZERO;
        for (int k = 1; termo.abs().compareTo(EPSILON) > 0; k += 2) {
            soma = soma.add(termo.divide(BigDecimal.valueOf(k), INTERNO), INTERNO);
            termo = termo.multiply(z2, INTERNO);
        }
        return soma.multiply(DOIS).multiply(new BigDecimal(BigInteger.ONE.shiftLeft(raizes)), INTERNO);
    }

    /** Exponencial: divide o argumento por 2 até ficar pequeno, soma a série de Taylor e eleva ao quadrado de volta. */
    public static BigDecimal exp(BigDecimal x) {
        int metades = 0;
        BigDecimal y = x;
        while (y.abs().compareTo(LIMITE_SERIE) > 0) {
            y = y.divide(DOIS, INTERNO);
            metades++;
        }
        BigDecimal soma = BigDecimal.ONE;
        BigDecimal termo = BigDecimal.ONE;
        for (int k = 1; termo.abs().compareTo(EPSILON) > 0; k++) {
            termo = termo.multiply(y, INTERNO).divide(BigDecimal.valueOf(k), INTERNO);
            soma = soma.add(termo, INTERNO);
        }
        for (int i = 0; i < metades; i++) {
            soma = soma.multiply(soma, INTERNO);
        }
        return soma.round(MC);
    }
}
