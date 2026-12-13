package io.github.danhenriquex.brasilaberto.simulador.dominio;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.regex.Pattern;

/** Taxas em percentual. Exibidas com 6 casas, meio para o par; no cálculo, usadas sem arredondar (R3). */
public final class Percentual {

    private static final BigDecimal CEM = BigDecimal.valueOf(100);
    private static final Pattern TEXTO = Pattern.compile("-?\\d{1,5}(\\.\\d{1,6})?");

    private Percentual() {}

    /** Lê o texto de uma taxa em percentual, com até 6 casas. */
    public static BigDecimal ler(String texto) {
        if (texto == null || !TEXTO.matcher(texto).matches()) {
            throw new IllegalArgumentException("precisa ser uma taxa em percentual com até 6 casas decimais, como \"1.99\"");
        }
        return new BigDecimal(texto);
    }

    /** Lê um número JSON já convertido pelo texto original, com até 6 casas. */
    public static BigDecimal ler(BigDecimal numero) {
        if (numero.scale() > 6 && numero.stripTrailingZeros().scale() > 6) {
            throw new IllegalArgumentException("precisa ter no máximo 6 casas decimais");
        }
        if (numero.abs().compareTo(new BigDecimal("100000")) >= 0) {
            throw new IllegalArgumentException("precisa ter no máximo 5 dígitos antes da vírgula");
        }
        return numero.stripTrailingZeros().scale() < 0 ? numero.setScale(0) : numero;
    }

    /** Uma taxa já em percentual, com 6 casas. */
    public static String formatar(BigDecimal percentual) {
        return percentual.setScale(6, RoundingMode.HALF_EVEN).toPlainString();
    }

    /** Uma fração (0.0199) como percentual com 6 casas ("1.990000"). */
    public static String formatarFracao(BigDecimal fracao) {
        return formatar(fracao.multiply(CEM));
    }

    public static BigDecimal paraFracao(BigDecimal percentual) {
        return percentual.divide(CEM, Matematica.MC);
    }

    public static BigDecimal deFracao(BigDecimal fracao) {
        return fracao.multiply(CEM, Matematica.MC);
    }
}
