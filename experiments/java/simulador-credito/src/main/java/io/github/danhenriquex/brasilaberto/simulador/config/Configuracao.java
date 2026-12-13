package io.github.danhenriquex.brasilaberto.simulador.config;

import jakarta.validation.constraints.DecimalMax;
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
        @Min(value = 1, message = "precisa estar entre 1 e 65535") @Max(value = 65535, message = "precisa estar entre 1 e 65535") int porta) {

    public Configuracao {
        seriesUrl = seriesUrl == null ? null : seriesUrl.strip().replaceAll("/+$", "");
    }
}
