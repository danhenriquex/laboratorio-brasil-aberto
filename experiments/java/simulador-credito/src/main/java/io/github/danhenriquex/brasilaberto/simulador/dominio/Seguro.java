package io.github.danhenriquex.brasilaberto.simulador.dominio;

import java.math.BigDecimal;

/** O seguro de cada parcela, a partir do saldo antes dela (R4). Pago também na carência. */
public sealed interface Seguro {

    BigDecimal doMes(BigDecimal saldoAntes);

    Seguro NENHUM = new SemSeguro();

    static Seguro de(Pedido.SeguroPedido pedido) {
        if (pedido == null) {
            return NENHUM;
        }
        return switch (pedido.tipo()) {
            case FIXO -> new SeguroFixo(pedido.valor());
            case PERCENTUAL_SALDO -> new SeguroPercentualSaldo(Percentual.paraFracao(pedido.valor()));
        };
    }

    record SemSeguro() implements Seguro {
        @Override
        public BigDecimal doMes(BigDecimal saldoAntes) {
            return Dinheiro.ZERO;
        }
    }

    record SeguroFixo(BigDecimal valor) implements Seguro {
        @Override
        public BigDecimal doMes(BigDecimal saldoAntes) {
            return valor;
        }
    }

    /** {@code fracao} do saldo ao mês (0.0005 = 0,05%). */
    record SeguroPercentualSaldo(BigDecimal fracao) implements Seguro {
        @Override
        public BigDecimal doMes(BigDecimal saldoAntes) {
            return Dinheiro.arredondar(saldoAntes.multiply(fracao, Matematica.MC));
        }
    }
}
