package io.github.danhenriquex.brasilaberto.simulador.taxas;

import io.github.danhenriquex.brasilaberto.simulador.dominio.Limites;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Modalidades;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Modalidades.Modalidade;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.TaxaMediaMercado;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.TaxaPedido;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.TaxaSelic;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.Tomador;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Percentual;
import io.github.danhenriquex.brasilaberto.simulador.dominio.ResolvedorTaxa;
import io.github.danhenriquex.brasilaberto.simulador.dominio.TaxaUsada;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Taxas;
import io.github.danhenriquex.brasilaberto.simulador.erros.EntradaInvalida;
import io.github.danhenriquex.brasilaberto.simulador.erros.ErroInterno;
import java.math.BigDecimal;
import java.util.List;
import java.util.function.BiConsumer;

/**
 * A Selic e as taxas médias de mercado, pedidas ao E2 com cópia guardada (R7, R11). O spread entra na taxa
 * anual, e a soma vira mensal por equivalência composta (R6).
 */
public class TaxasReferencia implements ResolvedorTaxa.TaxasReferencia {

    private final ClienteSeries cliente;
    private final CacheTaxas cache;
    private final Limites limites;
    private final BiConsumer<String, String> aoUsarCache;

    public TaxasReferencia(ClienteSeries cliente, CacheTaxas cache) {
        this(cliente, cache, Limites.PADRAO, (chave, resultado) -> {});
    }

    /**
     * {@code limites}: os da configuração (a taxa mensal máxima vale também para referência + spread).
     * {@code aoUsarCache} recebe a chave ({@code selic} ou {@code serie}) e o resultado (acerto, falta ou desatualizado).
     */
    public TaxasReferencia(ClienteSeries cliente, CacheTaxas cache, Limites limites, BiConsumer<String, String> aoUsarCache) {
        this.cliente = cliente;
        this.cache = cache;
        this.limites = limites;
        this.aoUsarCache = aoUsarCache;
    }

    @Override
    public TaxaUsada resolver(TaxaPedido taxa, Tomador tomador, String correlacao) {
        Modalidade modalidade;
        BigDecimal spread;
        CacheTaxas.Entrada<ClienteSeries.Leitura> entrada;
        switch (taxa) {
            case TaxaSelic selic -> {
                modalidade = Modalidades.SELIC;
                spread = selic.spread();
                entrada = cache.obter("selic", () -> cliente.selic(correlacao));
            }
            case TaxaMediaMercado media -> {
                modalidade = Modalidades.mediaMercado(media.modalidade())
                        .orElseThrow(() -> new EntradaInvalida("taxa.modalidade", "modalidade desconhecida"));
                if (modalidade.tomador() != tomador) {
                    throw new EntradaInvalida("taxa.modalidade", "a modalidade " + modalidade.id() + " é de "
                            + modalidade.tomador().codigo() + ", e o tomador é " + tomador.codigo());
                }
                spread = media.spread();
                String serie = modalidade.serie();
                entrada = cache.obter("serie:" + serie, () -> cliente.ultimaObservacao(serie, correlacao));
            }
            default -> throw new ErroInterno("forma de taxa sem referência: " + taxa);
        }

        aoUsarCache.accept(taxa instanceof TaxaSelic ? "selic" : "serie", entrada.resultado());
        ClienteSeries.Leitura leitura = entrada.dados();
        BigDecimal anualPercentual = leitura.valor().add(spread);
        if (anualPercentual.signum() < 0) {
            throw new EntradaInvalida("taxa.spread", "a taxa de referência (" + Percentual.formatar(leitura.valor())
                    + "% a.a.) somada ao spread fica negativa (" + Percentual.formatar(anualPercentual) + "% a.a.)");
        }
        BigDecimal anual = Percentual.paraFracao(anualPercentual);
        BigDecimal mensal = Taxas.mensalDeAnual(anual);
        if (mensal.compareTo(limites.taxaMensalMax()) > 0) {
            throw new EntradaInvalida("taxa.spread", "a taxa de referência somada ao spread passa do limite de "
                    + limites.taxaMensalMaxTexto() + "% ao mês");
        }

        var referencia = new TaxaUsada.Referencia(modalidade.tipo(), modalidade, modalidade.serie(), leitura.nomeSerie(),
                leitura.valor(), leitura.dataReferencia());
        ClienteSeries.Origem origem = leitura.origem();
        // Se o E5 serviu a própria cópia vencida, a taxa está desatualizada mesmo que o E2 tenha dito o contrário (R7).
        boolean desatualizado = origem.desatualizado() || entrada.desatualizado();
        var procedencia = new TaxaUsada.Procedencia(origem.fonte(), origem.urlFonte(), origem.urlDocumentacao(),
                origem.licenca(), origem.coletadoEm(), desatualizado,
                List.of(new TaxaUsada.Consulta(origem.urlConsultada(), entrada.coletadoEm(), entrada.desatualizado())));
        return new TaxaUsada(modalidade.tipo().codigo(), mensal, anual, spread, referencia, procedencia);
    }
}
