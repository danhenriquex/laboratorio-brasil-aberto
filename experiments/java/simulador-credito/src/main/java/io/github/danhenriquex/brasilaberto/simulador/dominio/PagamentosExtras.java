package io.github.danhenriquex.brasilaberto.simulador.dominio;

import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.PagamentoExtraPedido;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.function.Function;
import java.util.stream.Collectors;

/**
 * Pagamentos feitos depois de uma parcela (R4). Reduzir o prazo mantém o valor de referência do trecho; reduzir
 * a parcela recalcula o valor de referência sobre o novo saldo, com as parcelas que faltam.
 */
public final class PagamentosExtras {

    public static final PagamentosExtras NENHUM = new PagamentosExtras(List.of());

    private final Map<Integer, PagamentoExtraPedido> porMes;

    public PagamentosExtras(List<PagamentoExtraPedido> extras) {
        this.porMes = extras.stream().collect(Collectors.toUnmodifiableMap(PagamentoExtraPedido::mes, Function.identity()));
    }

    public Optional<PagamentoExtraPedido> depoisDa(int numeroParcela) {
        return Optional.ofNullable(porMes.get(numeroParcela));
    }

    public boolean vazio() {
        return porMes.isEmpty();
    }
}
