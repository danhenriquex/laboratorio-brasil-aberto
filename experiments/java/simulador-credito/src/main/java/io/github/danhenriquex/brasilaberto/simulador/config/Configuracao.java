package io.github.danhenriquex.brasilaberto.simulador.config;

import io.github.danhenriquex.brasilaberto.simulador.dominio.Limites;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Percentual;
import jakarta.validation.Valid;
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.Digits;
import jakarta.validation.constraints.NotNull;
import java.math.BigDecimal;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

/**
 * Configuração do E5 (SIMULADOR_CREDITO_*, R14), mapeada no application.properties. Valores inválidos impedem a
 * partida, com o relatório "Property / Value / Reason" do Spring.
 *
 * <p>Prazo e validade ficam entre 1 ms e 10⁹ s, como no E4: abaixo de 1 ms o prazo arredonda para zero, e acima
 * de 10⁹ s a validade não cabe no relógio monotônico em nanossegundos. NaN e infinito são recusados (ADR 0001).
 */
@Validated
@ConfigurationProperties("simulador")
public record Configuracao(
        @NotBlank @Pattern(regexp = "^https?://.+", message = "precisa começar com http:// ou https://") String seriesUrl,
        @DecimalMin(value = "0.001", message = "precisa ser de pelo menos 0.001 (1 ms)")
        @DecimalMax(value = "1000000000", message = "precisa ser finito e de no máximo 1000000000 (10⁹ s)") double prazoSeriesS,
        @DecimalMin(value = "0.001", message = "precisa ser de pelo menos 0.001 (1 ms)")
        @DecimalMax(value = "1000000000", message = "precisa ser finito e de no máximo 1000000000 (10⁹ s)") double validadeS,
        @NotBlank String host,
        @Min(value = 1, message = "precisa estar entre 1 e 65535") @Max(value = 65535, message = "precisa estar entre 1 e 65535") int porta,
        @Valid @NotNull LimitesEntrada limites) {

    public Configuracao {
        seriesUrl = seriesUrl == null ? null : seriesUrl.strip().replaceAll("/+$", "");
    }

    /**
     * Limites de entrada do FR-030 ({@code SIMULADOR_CREDITO_VALOR_MIN}, {@code _VALOR_MAX}, {@code _PRAZO_MAX},
     * {@code _TAXA_MENSAL_MAX} em % ao mês, {@code _CARENCIA_MAX}, {@code _TARIFAS_MAX}, {@code _EXTRAS_MAX},
     * {@code _CASAS_DINHEIRO} e {@code _CASAS_TAXA}), com os padrões do R13. As faixas aceitas cabem no formato do
     * contrato (dinheiro até 12 dígitos inteiros e 2 casas; taxa com até 6 casas): as casas aceitas na entrada só
     * podem diminuir, porque a saída mantém as casas fixas do R12.
     */
    public record LimitesEntrada(
            @NotNull @DecimalMin(value = "0.01", message = "precisa ser de pelo menos 0.01")
            @Digits(integer = 12, fraction = 2, message = "precisa ter até 12 dígitos inteiros e 2 casas") BigDecimal valorMin,
            @NotNull @DecimalMin(value = "0.01", message = "precisa ser de pelo menos 0.01")
            @Digits(integer = 12, fraction = 2, message = "precisa ter até 12 dígitos inteiros e 2 casas") BigDecimal valorMax,
            @Min(value = 1, message = "precisa estar entre 1 e 1200") @Max(value = 1200, message = "precisa estar entre 1 e 1200") int prazoMax,
            @NotNull @DecimalMin(value = "0.000001", message = "precisa estar entre 0.000001 e 100 (% ao mês)")
            @DecimalMax(value = "100", message = "precisa estar entre 0.000001 e 100 (% ao mês)")
            @Digits(integer = 3, fraction = 6, message = "precisa ter até 6 casas decimais") BigDecimal taxaMensalMax,
            @Min(value = 1, message = "precisa estar entre 1 e 120") @Max(value = 120, message = "precisa estar entre 1 e 120") int carenciaMax,
            @Min(value = 0, message = "precisa estar entre 0 e 100") @Max(value = 100, message = "precisa estar entre 0 e 100") int tarifasMax,
            @Min(value = 0, message = "precisa estar entre 0 e 1200") @Max(value = 1200, message = "precisa estar entre 0 e 1200") int extrasMax,
            @Min(value = 0, message = "precisa estar entre 0 e 2") @Max(value = 2, message = "precisa estar entre 0 e 2") int casasDinheiro,
            @Min(value = 0, message = "precisa estar entre 0 e 6") @Max(value = 6, message = "precisa estar entre 0 e 6") int casasTaxa) {

        @AssertTrue(message = "o valor mínimo (SIMULADOR_CREDITO_VALOR_MIN) precisa ser no máximo o valor máximo (SIMULADOR_CREDITO_VALOR_MAX)")
        public boolean isFaixaDeValor() {
            return valorMin == null || valorMax == null || valorMin.compareTo(valorMax) <= 0;
        }

        @AssertTrue(message = "os valores mínimo e máximo (SIMULADOR_CREDITO_VALOR_MIN e _VALOR_MAX) precisam caber nas casas aceitas (SIMULADOR_CREDITO_CASAS_DINHEIRO)")
        public boolean isValoresNasCasas() {
            return valorMin == null || valorMax == null
                    || Math.max(valorMin.stripTrailingZeros().scale(), valorMax.stripTrailingZeros().scale()) <= casasDinheiro;
        }

        public Limites paraDominio() {
            return new Limites(valorMin.setScale(2), valorMax.setScale(2), prazoMax, Percentual.paraFracao(taxaMensalMax),
                    carenciaMax, tarifasMax, extrasMax, casasDinheiro, casasTaxa);
        }
    }
}
