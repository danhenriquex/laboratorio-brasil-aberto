package io.github.danhenriquex.brasilaberto.simulador.dominio;

import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.Tomador;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;

/**
 * Alíquotas de IOF nas operações de crédito (Decreto nº 6.306/2007, art. 7º), por tomador e período (R8),
 * conferidas no texto compilado do planalto.gov.br em 2026-12-13. Um período "não oferecido" é recusado com o
 * motivo, em vez de o serviço escolher uma versão das normas.
 */
public final class AliquotasIof {

    public static final LocalDate VERIFICADO_EM = LocalDate.of(2026, 12, 13);
    public static final int TETO_DIAS = 365;
    public static final LocalDate INICIO_COBERTO = LocalDate.of(2022, 1, 1);

    public static final List<String> FONTES = List.of(
            "https://www.planalto.gov.br/ccivil_03/_ato2007-2010/2007/decreto/d6306.htm",
            "https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/decreto/d12499.htm",
            "https://www.planalto.gov.br/ccivil_03/DLG/DLG176-2025-CN.htm");

    /** {@code diaria} e {@code adicional} em percentual; nulos no período não oferecido. */
    public record Periodo(Tomador tomador, LocalDate inicio, LocalDate fim, boolean oferecido, BigDecimal diaria,
            BigDecimal adicional, String norma, String verificacao, String motivo) {

        boolean contem(LocalDate data) {
            return !data.isBefore(inicio) && (fim == null || !data.isAfter(fim));
        }
    }

    private static final BigDecimal ADICIONAL = new BigDecimal("0.38");

    public static final List<Periodo> PERIODOS = List.of(
            new Periodo(Tomador.PESSOA_FISICA, INICIO_COBERTO, null, true, new BigDecimal("0.0082"), ADICIONAL,
                    "Decreto nº 6.306/2007, art. 7º, I, \"b\", 2 (redação do Decreto nº 8.392/2015), § 1º (teto de 365 dias) e § 15 (adicional)",
                    "confirmado", null),
            new Periodo(Tomador.PESSOA_JURIDICA, INICIO_COBERTO, LocalDate.of(2025, 5, 22), true, new BigDecimal("0.0041"), ADICIONAL,
                    "Decreto nº 6.306/2007, art. 7º, I, \"b\", 1 (redação anterior a 2025), § 1º e § 15",
                    "confirmado", null),
            new Periodo(Tomador.PESSOA_JURIDICA, LocalDate.of(2025, 5, 23), LocalDate.of(2025, 7, 15), false, null, null,
                    "Decretos nº 12.466/2025 e nº 12.499/2025, Decreto Legislativo nº 176/2025 e ADC 96 (STF)",
                    "parcial",
                    "as alíquotas de pessoa jurídica mudaram várias vezes neste período (Decretos 12.466 e 12.499/2025, "
                            + "Decreto Legislativo 176/2025 e ADC 96 no STF), e as datas exatas de cada mudança não foram "
                            + "confirmadas; o serviço não escolhe uma versão"),
            new Periodo(Tomador.PESSOA_JURIDICA, LocalDate.of(2025, 7, 16), null, true, new BigDecimal("0.0082"), ADICIONAL,
                    "Decreto nº 6.306/2007, art. 7º, I, \"b\", 1 (redação do Decreto nº 12.499/2025, validade restabelecida "
                            + "na ADC 96 do STF, mérito pendente), § 1º e § 15",
                    "parcial", null));

    private AliquotasIof() {}

    /**
     * O período que vale para o tomador na data, ou o motivo da recusa (data antes de 2022 ou período não
     * oferecido).
     */
    public static Optional<Periodo> vigente(Tomador tomador, LocalDate data) {
        return PERIODOS.stream().filter(p -> p.tomador() == tomador && p.contem(data)).findFirst();
    }

    /** Mensagem de recusa, ou vazio se o IOF pode ser calculado nesta data. */
    public static Optional<String> recusa(Tomador tomador, LocalDate data) {
        Optional<Periodo> periodo = vigente(tomador, data);
        if (periodo.isEmpty()) {
            return Optional.of("o serviço só calcula o IOF para contratações a partir de " + INICIO_COBERTO
                    + " (as alíquotas anteriores não foram verificadas); veja GET /v1/iof/aliquotas");
        }
        if (!periodo.get().oferecido()) {
            return Optional.of("IOF de pessoa jurídica entre 2025-05-23 e 2025-07-15 não é oferecido: " + periodo.get().motivo());
        }
        return Optional.empty();
    }
}
