package io.github.danhenriquex.brasilaberto.simulador.dominio;

import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.Sistema;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.TaxaInformada;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.TaxaSelic;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Premissas.Premissa;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Simulacao.Totais;
import java.math.BigDecimal;
import java.time.Clock;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

/**
 * Monta a simulação: resolve a taxa (pedindo ao E2 quando é de referência), calcula o cronograma, os custos, o
 * CET e os totais, e junta as premissas usadas. Não conhece o Spring nem o HTTP.
 */
public final class Simulador {

    private final ResolvedorTaxa resolvedor;
    private final Clock relogio;

    public Simulador(ResolvedorTaxa resolvedor, Clock relogio) {
        this.resolvedor = resolvedor;
        this.relogio = relogio;
    }

    public Simulacao.Resultado simular(Pedido pedido, String correlacao) {
        TaxaUsada taxa = resolvedor.resolver(pedido.taxa(), pedido.tomador(), correlacao);
        Set<Premissa> premissas = new LinkedHashSet<>();
        Simulacao simulacao = calcular(pedido, taxa, premissas);
        return new Simulacao.Resultado(simulacao, meta(pedido, taxa, premissas));
    }

    /** SAC e Price com a mesma taxa, resolvida uma vez só (FR-010). */
    public Simulacao.Comparacao comparar(Pedido pedido, String correlacao) {
        TaxaUsada taxa = resolvedor.resolver(pedido.taxa(), pedido.tomador(), correlacao);
        Set<Premissa> premissas = new LinkedHashSet<>();
        Simulacao sac = calcular(pedido.comSistema(Sistema.SAC), taxa, premissas);
        Simulacao price = calcular(pedido.comSistema(Sistema.PRICE), taxa, premissas);
        return new Simulacao.Comparacao(sac, price, meta(pedido, taxa, premissas));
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
        BigDecimal financiado = pedido.valor();
        BigDecimal liberado = pedido.valor();
        Cronograma cronograma = MotorCronograma.calcular(new MotorCronograma.Entrada(sistema(pedido.sistema()), financiado,
                taxa.mensal(), pedido.prazoMeses(), pedido.dataContratacao(), Carencia.de(pedido.carencia()),
                new PagamentosExtras(pedido.pagamentosExtras()), Seguro.de(pedido.seguro())));
        if (cronograma.linhas().size() < pedido.mesesCarencia() + pedido.prazoMeses() && pedido.pagamentosExtras().isEmpty()) {
            premissas.add(Premissas.PRAZO_ENCURTADO);
        }
        Cet.Resultado cet = Cet.calcular(liberado, pedido.dataContratacao(), cronograma);
        Totais totais = totais(cronograma, Dinheiro.ZERO, Dinheiro.ZERO, Dinheiro.ZERO, Dinheiro.ZERO);
        return new Simulacao(pedido.sistema(), taxa, pedido.valor(), financiado, liberado, null, pedido.tarifas(),
                cronograma, totais, cet, null);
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
