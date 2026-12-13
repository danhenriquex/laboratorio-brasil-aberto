package io.github.danhenriquex.brasilaberto.simulador.dominio;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;

/**
 * A taxa usada no cálculo. {@code mensal} e {@code anual} são frações com 34 dígitos (R3); {@code spread} em
 * pontos percentuais ao ano, nulo na taxa informada.
 */
public record TaxaUsada(String forma, BigDecimal mensal, BigDecimal anual, BigDecimal spread, Referencia referencia,
        Procedencia procedencia) {

    /** A taxa de referência do Banco Central usada, como o E2 a publicou ({@code valor} em % a.a.). */
    public record Referencia(Modalidades.Tipo tipo, Modalidades.Modalidade modalidade, String serie, String nomeSerie,
            BigDecimal valor, LocalDate dataReferencia) {}

    /** A procedência dada pelo E2, com as consultas do E5 ao E2. */
    public record Procedencia(String fonte, String urlFonte, String urlDocumentacao, String licenca, Instant coletadoEm,
            boolean desatualizado, List<Consulta> consultas) {}

    public record Consulta(String url, Instant coletadoEm, boolean desatualizado) {}

    public static TaxaUsada informada(BigDecimal mensal) {
        return new TaxaUsada("informada", mensal, Taxas.anualDeMensal(mensal), null, null, null);
    }
}
