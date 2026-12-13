package io.github.danhenriquex.brasilaberto.simulador.dominio;

import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.Tomador;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;

/**
 * As taxas de referência oferecidas (R11): a meta Selic e as taxas médias de juros das operações de crédito do
 * Banco Central, todas em % a.a. e servidas pelo E2. Nomes conferidos no portal de dados abertos do BCB.
 */
public final class Modalidades {

    public static final LocalDate VERIFICADO_EM = LocalDate.of(2026, 12, 13);
    public static final String SERIE_SELIC = "432";
    /** Todas as séries oferecidas são publicadas ao ano (R11). */
    public static final String UNIDADE = "% a.a.";
    /** Nome, unidade e periodicidade conferidos no portal de dados abertos do BCB em {@link #VERIFICADO_EM}. */
    public static final String VERIFICACAO = "confirmado";

    public enum Tipo {
        SELIC("selic"), MEDIA_MERCADO("media_mercado");

        private final String codigo;

        Tipo(String codigo) {
            this.codigo = codigo;
        }

        public String codigo() {
            return codigo;
        }
    }

    /** {@code tomador} é nulo na Selic, que vale para os dois. */
    public record Modalidade(String id, String nome, Tipo tipo, Tomador tomador, String serie, String urlDocumentacao) {}

    private static final String PORTAL = "https://dadosabertos.bcb.gov.br/dataset/";

    public static final Modalidade SELIC = new Modalidade("selic", "Meta Selic definida pelo Copom", Tipo.SELIC, null,
            SERIE_SELIC, PORTAL + "432-taxa-de-juros---meta-selic-definida-pelo-copom");

    public static final List<Modalidade> TODAS = List.of(
            SELIC,
            media("veiculos-pf", "Aquisição de veículos (pessoa física, recursos livres)", Tomador.PESSOA_FISICA, "20749",
                    "20749-taxa-media-de-juros-das-operacoes-de-credito-com-recursos-livres---pessoas-fisicas---aquisica"),
            media("imobiliario-mercado-pf", "Financiamento imobiliário com taxas de mercado (pessoa física, recursos direcionados)",
                    Tomador.PESSOA_FISICA, "20772",
                    "20772-taxa-media-de-juros-das-operacoes-de-credito-com-recursos-direcionados---pessoas-fisicas---fi"),
            media("imobiliario-regulado-pf", "Financiamento imobiliário com taxas reguladas (pessoa física, recursos direcionados)",
                    Tomador.PESSOA_FISICA, "20773",
                    "20773-taxa-media-de-juros-das-operacoes-de-credito-com-recursos-direcionados---pessoas-fisicas---fi"),
            media("pessoal-nao-consignado-pf", "Crédito pessoal não consignado (pessoa física, recursos livres)",
                    Tomador.PESSOA_FISICA, "20742",
                    "20742-taxa-media-de-juros-das-operacoes-de-credito-com-recursos-livres---pessoas-fisicas---credito-"),
            media("consignado-inss-pf", "Crédito pessoal consignado para aposentados e pensionistas do INSS (pessoa física, recursos livres)",
                    Tomador.PESSOA_FISICA, "20746",
                    "20746-taxa-media-de-juros-das-operacoes-de-credito-com-recursos-livres---pessoas-fisicas---credito-"),
            media("capital-giro-pj", "Capital de giro com prazo superior a 365 dias (pessoa jurídica, recursos livres)",
                    Tomador.PESSOA_JURIDICA, "20723",
                    "20723-taxa-media-de-juros-das-operacoes-de-credito-com-recursos-livres---pessoas-juridicas---capita"));

    private Modalidades() {}

    private static Modalidade media(String id, String nome, Tomador tomador, String serie, String pagina) {
        return new Modalidade(id, nome, Tipo.MEDIA_MERCADO, tomador, serie, PORTAL + pagina);
    }

    /** Só as de taxa média (para {@code taxa.forma = media_mercado}). */
    public static Optional<Modalidade> mediaMercado(String id) {
        return TODAS.stream().filter(m -> m.tipo() == Tipo.MEDIA_MERCADO && m.id().equals(id)).findFirst();
    }

    public static List<String> idsMediaMercado() {
        return TODAS.stream().filter(m -> m.tipo() == Tipo.MEDIA_MERCADO).map(Modalidade::id).toList();
    }
}
