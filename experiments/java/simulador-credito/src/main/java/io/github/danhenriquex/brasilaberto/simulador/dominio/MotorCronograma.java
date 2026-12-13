package io.github.danhenriquex.brasilaberto.simulador.dominio;

import io.github.danhenriquex.brasilaberto.simulador.dominio.Cronograma.Linha;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.Efeito;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.PagamentoExtraPedido;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

/**
 * Percorre os meses e pergunta a cada regra só o que é dela (R4): o sistema de amortização dá o valor de
 * referência e a amortização; a carência diz se o mês é de carência e o que fazer com os juros; os pagamentos
 * extras dizem o que acontece depois de cada parcela; o seguro dá o seguro do mês.
 *
 * <p>Um trecho começa no fim da carência e a cada pagamento extra que reduz a parcela. A última parcela de um
 * trecho amortiza o saldo inteiro e absorve a diferença de centavos. A amortização nunca passa do saldo: quando o
 * alcança antes do prazo (um pagamento extra que reduz o prazo, ou centavos arredondados para cima num prazo
 * longo), a tabela termina ali.
 */
public final class MotorCronograma {

    public record Entrada(SistemaAmortizacao sistema, BigDecimal financiado, BigDecimal taxaMensal, int prazoMeses,
            LocalDate contratacao, Carencia carencia, PagamentosExtras extras, Seguro seguro) {}

    private MotorCronograma() {}

    /** Vencimento da parcela {@code k}: a contratação mais {@code k} meses, sempre contados da contratação (R5). */
    public static LocalDate vencimento(LocalDate contratacao, int k) {
        return contratacao.plusMonths(k);
    }

    public static Cronograma calcular(Entrada e) {
        List<Linha> linhas = new ArrayList<>();
        BigDecimal i = e.taxaMensal();
        BigDecimal saldo = e.financiado();
        int c = e.carencia().meses();

        for (int k = 1; k <= c; k++) {
            BigDecimal juros = Dinheiro.arredondar(saldo.multiply(i, Matematica.MC));
            BigDecimal seguro = e.seguro().doMes(saldo);
            BigDecimal jurosPagos = juros;
            if (e.carencia().incorporaJuros()) {
                saldo = saldo.add(juros);
                jurosPagos = Dinheiro.ZERO;
            }
            linhas.add(new Linha(k, vencimento(e.contratacao(), k), true, juros, jurosPagos, Dinheiro.ZERO, seguro,
                    jurosPagos.add(seguro), null, saldo));
        }

        int ultima = c + e.prazoMeses();
        BigDecimal referencia = e.sistema().valorReferencia(saldo, i, e.prazoMeses());
        for (int k = c + 1; k <= ultima && saldo.signum() > 0; k++) {
            BigDecimal juros = Dinheiro.arredondar(saldo.multiply(i, Matematica.MC));
            BigDecimal seguro = e.seguro().doMes(saldo);
            BigDecimal amortizacao = k == ultima ? saldo : e.sistema().amortizacao(referencia, juros);
            if (amortizacao.compareTo(saldo) > 0) {
                amortizacao = saldo;
            }
            saldo = saldo.subtract(amortizacao);

            BigDecimal usado = null;
            Optional<PagamentoExtraPedido> extra = saldo.signum() > 0 ? e.extras().depoisDa(k) : Optional.empty();
            if (extra.isPresent()) {
                usado = extra.get().valor().min(saldo);
                saldo = saldo.subtract(usado);
                if (saldo.signum() > 0 && extra.get().efeito() == Efeito.REDUZIR_PARCELA) {
                    referencia = e.sistema().valorReferencia(saldo, i, ultima - k);
                }
            }
            linhas.add(new Linha(k, vencimento(e.contratacao(), k), false, juros, juros, amortizacao, seguro,
                    juros.add(amortizacao).add(seguro), usado, saldo));
        }
        return new Cronograma(linhas);
    }
}
