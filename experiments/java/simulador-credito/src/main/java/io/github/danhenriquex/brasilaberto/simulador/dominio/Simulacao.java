package io.github.danhenriquex.brasilaberto.simulador.dominio;

import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.Sistema;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.TarifaPedido;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Premissas.Premissa;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

/** Uma simulação pronta (data-model, "Simulacao"), com valores em BigDecimal. */
public record Simulacao(Sistema sistema, TaxaUsada taxa, BigDecimal valorDesejado, BigDecimal valorFinanciado,
        BigDecimal valorLiberado, IofCalculado iof, List<TarifaPedido> tarifas, Cronograma cronograma, Totais totais,
        Cet.Resultado cet, BigDecimal economiaJuros) {

    public int prazoFinalMeses() {
        return cronograma.linhas().size();
    }

    public record Totais(BigDecimal valorPago, BigDecimal juros, BigDecimal jurosIncorporados, BigDecimal amortizacao,
            BigDecimal seguro, BigDecimal tarifas, BigDecimal iof, BigDecimal pagamentosExtras) {}

    /** {@code null} em {@code iof} quando o pedido não tem IOF. Alíquotas em percentual. */
    public record IofCalculado(boolean isento, boolean isencaoDeclarada, Pedido.FormaPagamento formaPagamento,
            BigDecimal aliquotaDiaria, BigDecimal aliquotaAdicional, BigDecimal diario, BigDecimal adicional,
            BigDecimal total, String norma, AliquotasIof.Periodo vigencia) {}

    /** O {@code meta} de uma simulação (FR-032, FR-033). */
    public record Meta(Instant calculadoEm, List<Premissa> premissas, TaxaUsada.Procedencia taxaReferencia) {}

    public record Resultado(Simulacao simulacao, Meta meta) {}

    /** Os dois lados da comparação, tirados das mesmas simulações que {@code POST /v1/simulacoes} daria (FR-010). */
    public record Comparacao(Simulacao sac, Simulacao price, Meta meta) {}
}
