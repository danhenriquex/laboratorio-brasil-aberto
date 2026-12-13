package io.github.danhenriquex.brasilaberto.simulador.dominio;

import io.github.danhenriquex.brasilaberto.simulador.dominio.Cronograma.Linha;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;

/**
 * IOF nas operações de crédito (Decreto nº 6.306/2007, art. 7º; R8): a alíquota diária sobre o principal de cada
 * parcela, vezes os dias corridos até o vencimento (no máximo 365), somada e arredondada uma vez; mais o adicional
 * sobre o valor financiado. Calculado sobre o cronograma sem pagamentos extras.
 */
public final class Iof {

    public static final String NORMA_ISENCAO = "Decreto nº 6.306/2007: isenção ou alíquota zero declarada no pedido e "
            + "não verificada (exemplos: art. 9º, I, habitação; art. 8º, XXVI, motocicleta de pessoa física)";

    public static final int ITERACOES_MAX = 50;
    private static final BigDecimal CEM = BigDecimal.valueOf(100);

    public record Partes(BigDecimal diario, BigDecimal adicional) {
        public BigDecimal total() {
            return diario.add(adicional);
        }
    }

    private Iof() {}

    /**
     * O IOF de um financiamento de {@code base.financiado()}, com as alíquotas do período. Com juros da carência
     * incorporados, a base diária é só a parte de principal de cada amortização (interpretação do serviço).
     */
    public static Partes sobre(MotorCronograma.Entrada base, AliquotasIof.Periodo periodo) {
        MotorCronograma.Entrada semExtras = new MotorCronograma.Entrada(base.sistema(), base.financiado(), base.taxaMensal(),
                base.prazoMeses(), base.contratacao(), base.carencia(), PagamentosExtras.NENHUM, base.seguro());
        Cronograma cronograma = MotorCronograma.calcular(semExtras);
        BigDecimal proporcao = BigDecimal.ONE;
        int c = base.carencia().meses();
        if (c > 0 && base.carencia().incorporaJuros()) {
            BigDecimal saldoFimCarencia = cronograma.linhas().get(c - 1).saldo();
            proporcao = base.financiado().divide(saldoFimCarencia, Matematica.MC);
        }
        BigDecimal diaria = periodo.diaria().divide(CEM, Matematica.MC);
        LocalDate inicio = base.contratacao();
        BigDecimal soma = BigDecimal.ZERO;
        for (Linha l : cronograma.linhas()) {
            if (l.carencia()) {
                continue;
            }
            long dias = Math.min(ChronoUnit.DAYS.between(inicio, l.vencimento()), AliquotasIof.TETO_DIAS);
            soma = soma.add(l.amortizacao().multiply(proporcao, Matematica.MC).multiply(diaria, Matematica.MC)
                    .multiply(BigDecimal.valueOf(dias), Matematica.MC), Matematica.MC);
        }
        BigDecimal adicional = base.financiado().multiply(periodo.adicional().divide(CEM, Matematica.MC), Matematica.MC);
        return new Partes(Dinheiro.arredondar(soma), Dinheiro.arredondar(adicional));
    }
}
