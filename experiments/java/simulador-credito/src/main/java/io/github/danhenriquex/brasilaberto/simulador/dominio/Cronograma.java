package io.github.danhenriquex.brasilaberto.simulador.dominio;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.function.Function;

/** A tabela pronta. Todos os valores em reais, com 2 casas. */
public record Cronograma(List<Linha> linhas) {

    /** {@code pagamentoExtra} é nulo quando não houve pagamento extra depois da parcela. */
    public record Linha(int numero, LocalDate vencimento, boolean carencia, BigDecimal juros, BigDecimal jurosPagos,
            BigDecimal amortizacao, BigDecimal seguro, BigDecimal valor, BigDecimal pagamentoExtra, BigDecimal saldo) {

        public BigDecimal pagamentoExtraOuZero() {
            return pagamentoExtra == null ? Dinheiro.ZERO : pagamentoExtra;
        }
    }

    public Cronograma {
        linhas = List.copyOf(linhas);
    }

    public BigDecimal soma(Function<Linha, BigDecimal> coluna) {
        return linhas.stream().map(coluna).reduce(Dinheiro.ZERO, BigDecimal::add);
    }

    public BigDecimal jurosIncorporados() {
        return soma(l -> l.juros().subtract(l.jurosPagos()));
    }
}
