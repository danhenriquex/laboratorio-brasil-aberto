package io.github.danhenriquex.brasilaberto.simulador.dominio;

/** Os primeiros meses sem amortização (R4, R5): os juros são pagos ou somados ao saldo. */
public record Carencia(int meses, boolean incorporaJuros) {

    public static final Carencia NENHUMA = new Carencia(0, false);

    public static Carencia de(Pedido.CarenciaPedido pedido) {
        return pedido == null ? NENHUMA : new Carencia(pedido.meses(), pedido.juros() == Pedido.JurosCarencia.INCORPORADOS);
    }

    public boolean ehCarencia(int numeroParcela) {
        return numeroParcela <= meses;
    }
}
