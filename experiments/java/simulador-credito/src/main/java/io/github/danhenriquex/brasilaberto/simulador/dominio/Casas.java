package io.github.danhenriquex.brasilaberto.simulador.dominio;

import java.math.BigDecimal;

/** Contagem e descrição das casas decimais aceitas na entrada (R13, FR-030). */
final class Casas {

    private Casas() {}

    /** Casas escritas no texto, contando zeros à direita ("1.10" tem 2). */
    static int doTexto(String texto) {
        int ponto = texto.indexOf('.');
        return ponto < 0 ? 0 : texto.length() - ponto - 1;
    }

    /** Casas que o número realmente usa, sem contar zeros à direita (o JSON 1.10 tem 1). */
    static int doNumero(BigDecimal numero) {
        return Math.max(0, numero.stripTrailingZeros().scale());
    }

    static String descrever(int casas) {
        return switch (casas) {
            case 0 -> "nenhuma casa decimal";
            case 1 -> "até 1 casa decimal";
            default -> "até " + casas + " casas decimais";
        };
    }

    static String excesso(int casas) {
        return switch (casas) {
            case 0 -> "não pode ter casas decimais";
            case 1 -> "precisa ter no máximo 1 casa decimal";
            default -> "precisa ter no máximo " + casas + " casas decimais";
        };
    }
}
