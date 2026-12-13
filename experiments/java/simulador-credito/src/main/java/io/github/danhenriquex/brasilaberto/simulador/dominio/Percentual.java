package io.github.danhenriquex.brasilaberto.simulador.dominio;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.regex.Pattern;

/** Taxas em percentual. Exibidas com 6 casas, meio para o par; no cálculo, usadas sem arredondar (R3). */
public final class Percentual {

    private static final BigDecimal CEM = BigDecimal.valueOf(100);
    /** Casas aceitas no máximo (a saída sempre tem 6). */
    public static final int CASAS = 6;
    private static final Pattern TEXTO = Pattern.compile("-?\\d{1,5}(\\.\\d{1,6})?");

    private Percentual() {}

    /** Lê o texto de uma taxa em percentual, com até 6 casas. */
    public static BigDecimal ler(String texto) {
        return ler(texto, CASAS);
    }

    /** Lê o texto de uma taxa em percentual, com até {@code casas} casas (0 a 6). */
    public static BigDecimal ler(String texto, int casas) {
        if (texto == null || !TEXTO.matcher(texto).matches() || Casas.doTexto(texto) > casas) {
            throw new IllegalArgumentException("precisa ser uma taxa em percentual com " + Casas.descrever(casas)
                    + ", como \"" + (casas == 0 ? "2" : casas == 1 ? "1.9" : "1.99") + "\"");
        }
        return new BigDecimal(texto);
    }

    /** Lê um número JSON já convertido pelo texto original, com até 6 casas. */
    public static BigDecimal ler(BigDecimal numero) {
        return ler(numero, CASAS);
    }

    /** Lê um número JSON já convertido pelo texto original, com até {@code casas} casas (0 a 6). */
    public static BigDecimal ler(BigDecimal numero, int casas) {
        if (Casas.doNumero(numero) > casas) {
            throw new IllegalArgumentException(Casas.excesso(casas));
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
