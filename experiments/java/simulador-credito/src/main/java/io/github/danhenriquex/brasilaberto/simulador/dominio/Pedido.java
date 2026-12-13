package io.github.danhenriquex.brasilaberto.simulador.dominio;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;

/**
 * Pedido de simulação já lido e validado (data-model, "Entradas"). Os valores em dinheiro têm 2 casas; as
 * taxas estão em percentual, como foram informadas. {@code sistema} é nulo na comparação.
 */
public record Pedido(
        BigDecimal valor,
        int prazoMeses,
        Sistema sistema,
        LocalDate dataContratacao,
        TaxaPedido taxa,
        Tomador tomador,
        IofPedido iof,
        SeguroPedido seguro,
        List<TarifaPedido> tarifas,
        CarenciaPedido carencia,
        List<PagamentoExtraPedido> pagamentosExtras) {

    public Pedido {
        tarifas = List.copyOf(tarifas);
        pagamentosExtras = List.copyOf(pagamentosExtras);
    }

    public Pedido comSistema(Sistema outro) {
        return new Pedido(valor, prazoMeses, outro, dataContratacao, taxa, tomador, iof, seguro, tarifas, carencia, pagamentosExtras);
    }

    public Pedido semPagamentosExtras() {
        return new Pedido(valor, prazoMeses, sistema, dataContratacao, taxa, tomador, iof, seguro, tarifas, carencia, List.of());
    }

    public int mesesCarencia() {
        return carencia == null ? 0 : carencia.meses();
    }

    public Optional<IofPedido> iofOpcional() {
        return Optional.ofNullable(iof);
    }

    public enum Sistema {
        SAC("sac"), PRICE("price");

        private final String codigo;

        Sistema(String codigo) {
            this.codigo = codigo;
        }

        public String codigo() {
            return codigo;
        }
    }

    public enum Tomador {
        PESSOA_FISICA("pessoa_fisica"), PESSOA_JURIDICA("pessoa_juridica");

        private final String codigo;

        Tomador(String codigo) {
            this.codigo = codigo;
        }

        public String codigo() {
            return codigo;
        }
    }

    public enum Periodo { MENSAL, ANUAL }

    public enum FormaPagamento {
        A_VISTA("a_vista"), INCORPORADO("incorporado");

        private final String codigo;

        FormaPagamento(String codigo) {
            this.codigo = codigo;
        }

        /** O código no contrato; nas tarifas, a forma incorporada se escreve no feminino. */
        public String codigo() {
            return codigo;
        }

        public String codigoTarifa() {
            return this == A_VISTA ? "a_vista" : "incorporada";
        }
    }

    /** A taxa do pedido: exatamente uma das três formas (FR-020). Taxas e spreads em percentual. */
    public sealed interface TaxaPedido {}

    public record TaxaInformada(BigDecimal valor, Periodo periodo) implements TaxaPedido {}

    public record TaxaSelic(BigDecimal spread) implements TaxaPedido {}

    public record TaxaMediaMercado(String modalidade, BigDecimal spread) implements TaxaPedido {}

    public record IofPedido(FormaPagamento formaPagamento, boolean isento) {}

    public enum TipoSeguro { FIXO, PERCENTUAL_SALDO }

    /** {@code valor} em reais (fixo) ou em percentual do saldo ao mês. */
    public record SeguroPedido(TipoSeguro tipo, BigDecimal valor) {}

    public record TarifaPedido(String nome, BigDecimal valor, FormaPagamento formaPagamento) {}

    public enum JurosCarencia { PAGOS, INCORPORADOS }

    public record CarenciaPedido(int meses, JurosCarencia juros) {}

    public enum Efeito { REDUZIR_PRAZO, REDUZIR_PARCELA }

    public record PagamentoExtraPedido(int mes, BigDecimal valor, Efeito efeito) {}
}
