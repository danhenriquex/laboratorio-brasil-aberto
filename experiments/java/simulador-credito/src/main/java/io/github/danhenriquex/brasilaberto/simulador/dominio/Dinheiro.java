package io.github.danhenriquex.brasilaberto.simulador.dominio;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.regex.Pattern;

/** Reais em {@link BigDecimal} com 2 casas, arredondados meio para cima no momento em que nascem (R3). */
public final class Dinheiro {

    public static final BigDecimal ZERO = BigDecimal.ZERO.setScale(2);
    private static final Pattern TEXTO = Pattern.compile("-?\\d{1,12}(\\.\\d{1,2})?");

    private Dinheiro() {}

    public static BigDecimal arredondar(BigDecimal valor) {
        return valor.setScale(2, RoundingMode.HALF_UP);
    }

    /** Lê o texto decimal de um valor em reais, com até 2 casas. */
    public static BigDecimal ler(String texto) {
        if (texto == null || !TEXTO.matcher(texto).matches()) {
            throw new IllegalArgumentException("precisa ser um valor em reais com até 2 casas decimais, como \"1234.50\"");
        }
        return new BigDecimal(texto).setScale(2);
    }

    /** Lê um número JSON já convertido pelo texto original (nunca por double), com até 2 casas. */
    public static BigDecimal ler(BigDecimal numero) {
        if (numero.scale() > 2 && numero.stripTrailingZeros().scale() > 2) {
            throw new IllegalArgumentException("precisa ter no máximo 2 casas decimais");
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
