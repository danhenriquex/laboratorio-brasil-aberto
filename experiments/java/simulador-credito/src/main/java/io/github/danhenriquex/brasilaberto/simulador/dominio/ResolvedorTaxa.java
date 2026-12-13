package io.github.danhenriquex.brasilaberto.simulador.dominio;

import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.Periodo;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.TaxaInformada;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.TaxaPedido;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.Tomador;

/** Transforma a taxa do pedido na taxa usada. A taxa informada é resolvida aqui; as de referência, pela fonte (E2). */
public final class ResolvedorTaxa {

    /** A Selic e as taxas médias, pedidas ao E2. */
    public interface TaxasReferencia {
        TaxaUsada resolver(TaxaPedido taxa, Tomador tomador, String correlacao);
    }

    private final TaxasReferencia referencias;

    public ResolvedorTaxa(TaxasReferencia referencias) {
        this.referencias = referencias;
    }

    public TaxaUsada resolver(TaxaPedido taxa, Tomador tomador, String correlacao) {
        if (taxa instanceof TaxaInformada informada) {
            var fracao = Percentual.paraFracao(informada.valor());
            return TaxaUsada.informada(informada.periodo() == Periodo.MENSAL ? fracao : Taxas.mensalDeAnual(fracao));
        }
        return referencias.resolver(taxa, tomador, correlacao);
    }
}
