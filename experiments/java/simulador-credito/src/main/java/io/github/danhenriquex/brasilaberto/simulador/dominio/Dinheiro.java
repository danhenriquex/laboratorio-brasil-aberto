package io.github.danhenriquex.brasilaberto.simulador.dominio;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.regex.Pattern;

/** Reais em {@link BigDecimal} com 2 casas, arredondados meio para cima no momento em que nascem (R3). */
public final class Dinheiro {

    public static final BigDecimal ZERO = BigDecimal.ZERO.setScale(2);
    /** Casas aceitas no máximo (a saída sempre tem 2). */
    public static final int CASAS = 2;
    private static final Pattern TEXTO = Pattern.compile("-?\\d{1,12}(\\.\\d{1,2})?");

    private static final String[] EXEMPLOS = {"1234", "1234.5", "1234.50"};

    private Dinheiro() {}

    public static BigDecimal arredondar(BigDecimal valor) {
        return valor.setScale(2, RoundingMode.HALF_UP);
    }

    /** Lê o texto decimal de um valor em reais, com até 2 casas. */
    public static BigDecimal ler(String texto) {
        return ler(texto, CASAS);
    }

    /** Lê o texto decimal de um valor em reais, com até {@code casas} casas (0 a 2). */
    public static BigDecimal ler(String texto, int casas) {
        if (texto == null || !TEXTO.matcher(texto).matches() || Casas.doTexto(texto) > casas) {
            throw new IllegalArgumentException("precisa ser um valor em reais com " + Casas.descrever(casas)
                    + ", como \"" + EXEMPLOS[casas] + "\"");
        }
        return new BigDecimal(texto).setScale(2);
    }

    /** Lê um número JSON já convertido pelo texto original (nunca por double), com até 2 casas. */
    public static BigDecimal ler(BigDecimal numero) {
        return ler(numero, CASAS);
    }

    /** Lê um número JSON já convertido pelo texto original, com até {@code casas} casas (0 a 2). */
    public static BigDecimal ler(BigDecimal numero, int casas) {
        if (Casas.doNumero(numero) > casas) {
            throw new IllegalArgumentException(Casas.excesso(casas));
        }
        if (numero.abs().compareTo(new BigDecimal("1e12")) >= 0) {
            throw new IllegalArgumentException("precisa ter no máximo 12 dígitos antes da vírgula");
        }
        return numero.setScale(2, RoundingMode.UNNECESSARY);
    }

    /** Texto com 2 casas, como no contrato. */
    public static String formatar(BigDecimal valor) {
        return arredondar(valor).toPlainString();
    }
}
