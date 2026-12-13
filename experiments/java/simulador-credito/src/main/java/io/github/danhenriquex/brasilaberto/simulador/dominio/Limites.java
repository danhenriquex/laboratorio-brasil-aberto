package io.github.danhenriquex.brasilaberto.simulador.dominio;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.Objects;

/**
 * Limites de entrada (R13). Os do FR-030 (valor, prazo, taxa, carência, número de tarifas e de pagamentos extras)
 * vêm da configuração ({@code SIMULADOR_CREDITO_*}), com {@link #PADRAO} quando não informados; os demais são
 * fixos e documentados no contrato.
 *
 * @param taxaMensalMax taxa mensal máxima como fração (0.30 = 30% a.m.)
 */
public record Limites(BigDecimal valorMin, BigDecimal valorMax, int prazoMax, BigDecimal taxaMensalMax, int carenciaMax,
        int tarifasMax, int extrasMax) {

    public static final Limites PADRAO = new Limites(new BigDecimal("100.00"), new BigDecimal("100000000.00"), 600,
            new BigDecimal("0.30"), 60, 10, 120);

    public static final int PRAZO_MIN = 1;
    public static final LocalDate DATA_MIN = LocalDate.of(2000, 1, 1);
    public static final int NOME_TARIFA_MAX = 60;
    public static final BigDecimal TARIFA_MIN = new BigDecimal("0.01");
    public static final BigDecimal TARIFA_MAX = new BigDecimal("1000000.00");
    public static final BigDecimal EXTRA_MIN = new BigDecimal("0.01");
    public static final BigDecimal SEGURO_FIXO_MIN = new BigDecimal("0.01");
    public static final BigDecimal SEGURO_FIXO_MAX = new BigDecimal("100000.00");
    public static final BigDecimal SEGURO_PERCENTUAL_MIN = new BigDecimal("0.000001");
    public static final BigDecimal SEGURO_PERCENTUAL_MAX = new BigDecimal("5");

    public Limites {
        Objects.requireNonNull(valorMin);
        Objects.requireNonNull(valorMax);
        Objects.requireNonNull(taxaMensalMax);
        if (valorMin.signum() <= 0 || valorMin.compareTo(valorMax) > 0) {
            throw new IllegalArgumentException("o valor mínimo precisa ser positivo e no máximo o valor máximo");
        }
        if (prazoMax < PRAZO_MIN || carenciaMax < 1 || tarifasMax < 0 || extrasMax < 0 || taxaMensalMax.signum() <= 0) {
            throw new IllegalArgumentException("limites de entrada fora do intervalo aceito");
        }
        // Forma única (equals de record compara a escala do BigDecimal).
        valorMin = valorMin.setScale(2);
        valorMax = valorMax.setScale(2);
        taxaMensalMax = taxaMensalMax.stripTrailingZeros();
    }

    /** A taxa máxima em percentual ao mês, sem zeros à direita ("30", "2.5"). */
    public String taxaMensalMaxTexto() {
        return Percentual.deFracao(taxaMensalMax).stripTrailingZeros().toPlainString();
    }
}
