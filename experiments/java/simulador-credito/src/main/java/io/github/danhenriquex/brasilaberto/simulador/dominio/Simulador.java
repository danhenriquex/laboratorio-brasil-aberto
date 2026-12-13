package io.github.danhenriquex.brasilaberto.simulador.dominio;

import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.FormaPagamento;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.IofPedido;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.Sistema;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.TaxaInformada;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.TaxaSelic;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Premissas.Premissa;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Simulacao.Totais;
import io.github.danhenriquex.brasilaberto.simulador.erros.EntradaInvalida;
import io.github.danhenriquex.brasilaberto.simulador.erros.ErroInterno;
import java.math.BigDecimal;
import java.time.Clock;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import java.util.function.ObjDoubleConsumer;

/**
 * Monta a simulação: resolve a taxa (pedindo ao E2 quando é de referência), calcula o cronograma, os custos, o
 * CET e os totais, e junta as premissas usadas. Não conhece o Spring nem o HTTP.
 */
public final class Simulador {

    /** Nomes das operações medidas, passados ao {@code aoCalcular}. */
    public static final String SIMULACAO = "simulacao";
    public static final String COMPARACAO = "comparacao";

    private final ResolvedorTaxa resolvedor;
    private final Clock relogio;
    private final ObjDoubleConsumer<String> aoCalcular;

    public Simulador(ResolvedorTaxa resolvedor, Clock relogio) {
        this(resolvedor, relogio, (operacao, segundos) -> {});
    }

    /** {@code aoCalcular} recebe a operação e o tempo de cálculo em segundos, sem a resolução da taxa (E2). */
    public Simulador(ResolvedorTaxa resolvedor, Clock relogio, ObjDoubleConsumer<String> aoCalcular) {
        this.resolvedor = resolvedor;
        this.relogio = relogio;
        this.aoCalcular = aoCalcular;
    }

    public Simulacao.Resultado simular(Pedido pedido, String correlacao) {
        TaxaUsada taxa = resolvedor.resolver(pedido.taxa(), pedido.tomador(), correlacao);
        long inicio = System.nanoTime();
        try {
            Set<Premissa> premissas = new LinkedHashSet<>();
            Simulacao simulacao = calcular(pedido, taxa, premissas);
            return new Simulacao.Resultado(simulacao, meta(pedido, taxa, premissas));
        } finally {
            aoCalcular.accept(SIMULACAO, (System.nanoTime() - inicio) / 1e9);
        }
    }

    /** SAC e Price com a mesma taxa, resolvida uma vez só (FR-010). */
    public Simulacao.Comparacao comparar(Pedido pedido, String correlacao) {
        TaxaUsada taxa = resolvedor.resolver(pedido.taxa(), pedido.tomador(), correlacao);
        long inicio = System.nanoTime();
        try {
            Set<Premissa> premissas = new LinkedHashSet<>();
            Simulacao sac = calcular(pedido.comSistema(Sistema.SAC), taxa, premissas);
            Simulacao price = calcular(pedido.comSistema(Sistema.PRICE), taxa, premissas);
            return new Simulacao.Comparacao(sac, price, meta(pedido, taxa, premissas));
        } finally {
            aoCalcular.accept(COMPARACAO, (System.nanoTime() - inicio) / 1e9);
        }
    }

    private Simulacao.Meta meta(Pedido pedido, TaxaUsada taxa, Set<Premissa> usadas) {
        List<Premissa> premissas = new ArrayList<>(List.of(Premissas.ARREDONDAMENTO, Premissas.CONVERSAO_TAXA,
                Premissas.VENCIMENTO, Premissas.JUROS_MENSAIS));
        if (!(pedido.taxa() instanceof TaxaInformada)) {
            premissas.add(pedido.taxa() instanceof TaxaSelic ? Premissas.TAXA_SELIC : Premissas.TAXA_MEDIA);
        }
        premissas.addAll(usadas);
        premissas.add(Premissas.SEM_CORRECAO);
        premissas.add(Premissas.CET_NORMA);
        premissas.add(Premissas.CET_MENSAL_DERIVADO);
        if (pedido.tomador() == Pedido.Tomador.PESSOA_JURIDICA) {
            premissas.add(Premissas.CET_TOMADOR);
        }
        return new Simulacao.Meta(relogio.instant(), List.copyOf(new LinkedHashSet<>(premissas)), taxa.procedencia());
    }

    private static SistemaAmortizacao sistema(Sistema sistema) {
        return sistema == Sistema.SAC ? new Sac() : new Price();
    }

    private Simulacao calcular(Pedido pedido, TaxaUsada taxa, Set<Premissa> premissas) {
        BigDecimal desejado = pedido.valor();
        BigDecimal incorporadas = somaTarifas(pedido, FormaPagamento.INCORPORADO);
        BigDecimal aVista = somaTarifas(pedido, FormaPagamento.A_VISTA);
        Carencia carencia = Carencia.de(pedido.carencia());
        Seguro seguro = Seguro.de(pedido.seguro());
        PagamentosExtras extras = new PagamentosExtras(pedido.pagamentosExtras());

        BigDecimal financiado = desejado.add(incorporadas);
        Simulacao.IofCalculado iof = null;
        BigDecimal iofTotal = Dinheiro.ZERO;
        BigDecimal iofVista = Dinheiro.ZERO;
        IofPedido pedidoIof = pedido.iof();
        if (pedidoIof != null && pedidoIof.isento()) {
            iof = new Simulacao.IofCalculado(true, true, pedidoIof.formaPagamento(), null, null, Dinheiro.ZERO, Dinheiro.ZERO,
                    Dinheiro.ZERO, Iof.NORMA_ISENCAO, null);
            premissas.add(Premissas.IOF_ISENCAO);
        } else if (pedidoIof != null) {
            AliquotasIof.Periodo periodo = AliquotasIof.vigente(pedido.tomador(), pedido.dataContratacao())
                    .filter(AliquotasIof.Periodo::oferecido)
                    .orElseThrow(() -> new ErroInterno("período de IOF não oferecido passou pela validação"));
            if (pedidoIof.formaPagamento() == FormaPagamento.INCORPORADO) {
                financiado = financiadoComIof(pedido, taxa, desejado.add(incorporadas), carencia, seguro, periodo);
                premissas.add(Premissas.IOF_INCORPORADO);
            }
            Iof.Partes partes = Iof.sobre(entrada(pedido, taxa, financiado, carencia, PagamentosExtras.NENHUM, seguro), periodo);
            iofTotal = partes.total();
            if (pedidoIof.formaPagamento() == FormaPagamento.A_VISTA) {
                iofVista = iofTotal;
            }
            iof = new Simulacao.IofCalculado(false, false, pedidoIof.formaPagamento(), periodo.diaria(), periodo.adicional(),
                    partes.diario(), partes.adicional(), iofTotal, periodo.norma(), periodo);
            premissas.add(Premissas.IOF_CALCULO);
            if (pedido.tomador() == Pedido.Tomador.PESSOA_JURIDICA) {
                premissas.add(Premissas.IOF_PJ);
            }
            if (carencia.meses() > 0 && carencia.incorporaJuros()) {
                premissas.add(Premissas.IOF_CARENCIA);
            }
            if (!extras.vazio()) {
                premissas.add(Premissas.IOF_EXTRAS);
            }
        }
        BigDecimal liberado = desejado.subtract(aVista).subtract(iofVista);
        if (liberado.signum() <= 0) {
            throw new EntradaInvalida("valor", "o IOF à vista e as tarifas à vista consomem todo o valor desejado; "
                    + "o valor liberado seria " + Dinheiro.formatar(liberado));
        }

        Cronograma cronograma = MotorCronograma.calcular(entrada(pedido, taxa, financiado, carencia, extras, seguro));
        if (cronograma.linhas().size() < pedido.mesesCarencia() + pedido.prazoMeses() && extras.vazio()) {
            premissas.add(Premissas.PRAZO_ENCURTADO);
        }
        if (pedido.seguro() != null) {
            premissas.add(Premissas.SEGURO);
        }
        if (!pedido.tarifas().isEmpty()) {
            premissas.add(Premissas.TARIFAS);
        }
        if (carencia.meses() > 0) {
            premissas.add(Premissas.CARENCIA);
        }
        BigDecimal economia = null;
        if (!extras.vazio()) {
            premissas.add(Premissas.PAGAMENTOS_EXTRAS);
            Cronograma semExtras = MotorCronograma.calcular(entrada(pedido, taxa, financiado, carencia, PagamentosExtras.NENHUM, seguro));
            economia = semExtras.soma(Cronograma.Linha::jurosPagos).subtract(cronograma.soma(Cronograma.Linha::jurosPagos));
        }
        Cet.Resultado cet = Cet.calcular(liberado, pedido.dataContratacao(), cronograma);
        Totais totais = totais(cronograma, incorporadas.add(aVista), aVista, iofTotal, iofVista);
        return new Simulacao(pedido.sistema(), taxa, desejado, financiado, liberado, iof, pedido.tarifas(), cronograma,
                totais, cet, economia);
    }

    /**
     * IOF incorporado (R8): o valor financiado é o desejado mais as tarifas incorporadas mais o IOF sobre o próprio
     * valor financiado, resolvido por ponto fixo em centavos.
     */
    private static BigDecimal financiadoComIof(Pedido pedido, TaxaUsada taxa, BigDecimal semIof, Carencia carencia,
            Seguro seguro, AliquotasIof.Periodo periodo) {
        BigDecimal financiado = semIof;
        for (int n = 0; n < Iof.ITERACOES_MAX; n++) {
            Iof.Partes partes = Iof.sobre(entrada(pedido, taxa, financiado, carencia, PagamentosExtras.NENHUM, seguro), periodo);
            BigDecimal novo = semIof.add(partes.total());
            if (novo.compareTo(financiado) == 0) {
                return financiado;
            }
            financiado = novo;
        }
        throw new ErroInterno("o IOF incorporado não convergiu em " + Iof.ITERACOES_MAX + " iterações");
    }

    private static MotorCronograma.Entrada entrada(Pedido pedido, TaxaUsada taxa, BigDecimal financiado, Carencia carencia,
            PagamentosExtras extras, Seguro seguro) {
        return new MotorCronograma.Entrada(sistema(pedido.sistema()), financiado, taxa.mensal(), pedido.prazoMeses(),
                pedido.dataContratacao(), carencia, extras, seguro);
    }

    private static BigDecimal somaTarifas(Pedido pedido, FormaPagamento forma) {
        return pedido.tarifas().stream().filter(t -> t.formaPagamento() == forma).map(Pedido.TarifaPedido::valor)
                .reduce(Dinheiro.ZERO, BigDecimal::add);
    }

    static Totais totais(Cronograma c, BigDecimal tarifas, BigDecimal tarifasVista, BigDecimal iof, BigDecimal iofVista) {
        BigDecimal extras = c.soma(Cronograma.Linha::pagamentoExtraOuZero);
        return new Totais(
                c.soma(Cronograma.Linha::valor).add(extras).add(tarifasVista).add(iofVista),
                c.soma(Cronograma.Linha::jurosPagos),
                c.jurosIncorporados(),
                c.soma(Cronograma.Linha::amortizacao).add(extras),
                c.soma(Cronograma.Linha::seguro),
                tarifas,
                iof,
                extras);
    }
}
