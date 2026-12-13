package io.github.danhenriquex.brasilaberto.simulador.dominio;

import java.math.BigDecimal;
import java.time.LocalDate;

/**
 * Limites de entrada (R13). Ficam fixos no código: nenhum caso de uso pediu outros limites, e torná-los
 * configuráveis seria configuração sem necessidade comprovada (Constituição X). Ver "Decisões da implementação".
 */
public final class Limites {

    public static final BigDecimal VALOR_MIN = new BigDecimal("100.00");
    public static final BigDecimal VALOR_MAX = new BigDecimal("100000000.00");
    public static final int PRAZO_MIN = 1;
    public static final int PRAZO_MAX = 600;
    /** Taxa mensal máxima, como fração (30% a.m.). */
    public static final BigDecimal TAXA_MENSAL_MAX = new BigDecimal("0.30");
    public static final LocalDate DATA_MIN = LocalDate.of(2000, 1, 1);
    public static final int CARENCIA_MAX = 60;
    public static final int TARIFAS_MAX = 10;
    public static final int NOME_TARIFA_MAX = 60;
    public static final BigDecimal TARIFA_MIN = new BigDecimal("0.01");
    public static final BigDecimal TARIFA_MAX = new BigDecimal("1000000.00");
    public static final int EXTRAS_MAX = 120;
    public static final BigDecimal EXTRA_MIN = new BigDecimal("0.01");
    public static final BigDecimal SEGURO_FIXO_MIN = new BigDecimal("0.01");
    public static final BigDecimal SEGURO_FIXO_MAX = new BigDecimal("100000.00");
    public static final BigDecimal SEGURO_PERCENTUAL_MIN = new BigDecimal("0.000001");
    public static final BigDecimal SEGURO_PERCENTUAL_MAX = new BigDecimal("5");

    private Limites() {}
}
