package io.github.danhenriquex.brasilaberto.simulador.dominio;

import java.time.LocalDate;

/** As premissas que a resposta explica (FR-032), com o texto de cada uma, e o aviso fixo (FR-033). */
public final class Premissas {

    public static final LocalDate VERSAO_REGRAS = LocalDate.of(2026, 12, 13);

    public static final String AVISO = "É uma simulação. Os valores de uma operação real dependem da instituição e do "
            + "contrato. O serviço não oferece crédito, não recomenda um sistema, um prazo, a contratação ou a "
            + "antecipação de pagamentos, e não compara ofertas reais.";

    public record Premissa(String id, String texto) {}

    private Premissas() {}

    public static final Premissa ARREDONDAMENTO = new Premissa("arredondamento",
            "Cada valor em reais é arredondado para centavos quando nasce (juros, amortização, seguro, IOF), meio para "
                    + "cima. A diferença de centavos de cada trecho da tabela vai só para a última parcela do trecho.");
    public static final Premissa CONVERSAO_TAXA = new Premissa("conversao-taxa",
            "Taxas anuais viram mensais por equivalência composta: (1 + taxa anual)^(1/12) − 1. O cálculo usa a taxa "
                    + "mensal com 34 dígitos; a resposta a mostra com 6 casas.");
    public static final Premissa VENCIMENTO = new Premissa("vencimento",
            "A parcela k vence na data de contratação mais k meses; quando o dia não existe no mês, vale o último dia "
                    + "do mês.");
    public static final Premissa JUROS_MENSAIS = new Premissa("juros-mensais",
            "Os juros de cada parcela são de um mês sobre o saldo devedor, sem pró-rata por dias corridos. Os dias "
                    + "corridos só entram no IOF e no CET.");
    public static final Premissa PRAZO_ENCURTADO = new Premissa("prazo-encurtado",
            "A amortização de uma parcela nunca passa do saldo devedor. Quando a alcança antes do prazo informado, a "
                    + "tabela termina ali, e o prazo final fica menor que o informado.");
    public static final Premissa CET_NORMA = new Premissa("cet-norma",
            "O CET segue a Resolução CMN nº 4.881/2020, art. 4º: é a taxa anual que iguala o valor liberado aos "
                    + "pagamentos (parcelas com juros, amortização e seguro, e pagamentos extras), com os prazos em dias "
                    + "corridos sobre 365, arredondada em 2 casas pela NBR 5891 (meio para o par).");
    public static final Premissa CET_MENSAL_DERIVADO = new Premissa("cet-mensal-derivado",
            "O CET mensal equivalente é derivado do anual, (1 + CET)^(1/12) − 1. Não é o número da norma.");
    public static final Premissa CET_TOMADOR = new Premissa("cet-tomador",
            "A Resolução CMN nº 4.881/2020 vale para pessoas naturais, empresários individuais, microempresas e "
                    + "empresas de pequeno porte (art. 1º). Para os demais tomadores, o CET é calculado pela mesma "
                    + "fórmula, como referência.");
    public static final Premissa IOF_CALCULO = new Premissa("iof-calculo",
            "IOF pelo Decreto nº 6.306/2007, art. 7º: alíquota diária sobre o principal de cada parcela, multiplicada "
                    + "pelos dias corridos da contratação ao vencimento, com teto de 365 dias por parcela (§ 1º), mais o "
                    + "adicional de 0,38% sobre o valor financiado (§ 15). O total diário é arredondado uma vez só.");
    public static final Premissa IOF_PJ = new Premissa("iof-pessoa-juridica",
            "Para pessoa jurídica, o serviço usa as alíquotas do regime geral. O Simples Nacional e outras alíquotas "
                    + "especiais estão fora do escopo.");
    public static final Premissa IOF_INCORPORADO = new Premissa("iof-incorporado",
            "Com o IOF incorporado, o valor financiado é o valor desejado mais as tarifas incorporadas mais o IOF "
                    + "calculado sobre o próprio valor financiado, resolvido por iterações em centavos até o valor não "
                    + "mudar. O decreto não trata o caso: é uma interpretação do serviço, que segue a prática de mercado.");
    public static final Premissa IOF_ISENCAO = new Premissa("iof-isencao-declarada",
            "A isenção de IOF foi declarada no pedido e não foi verificada pelo serviço. Exemplos de isenção e de "
                    + "alíquota zero: financiamento habitacional (Decreto nº 6.306/2007, art. 9º, I) e compra de "
                    + "motocicleta por pessoa física (art. 8º, XXVI).");
    public static final Premissa IOF_CARENCIA = new Premissa("iof-carencia",
            "Com juros da carência incorporados, a base do IOF diário é só a parte de principal de cada amortização, na "
                    + "proporção valor financiado / saldo no fim da carência. É uma interpretação do serviço.");
    public static final Premissa IOF_EXTRAS = new Premissa("iof-pagamentos-extras",
            "O IOF é calculado na contratação, sobre o cronograma sem os pagamentos extras, e não é recalculado nem "
                    + "restituído quando eles acontecem.");
    public static final Premissa SEGURO = new Premissa("seguro",
            "O seguro é pago com cada parcela, inclusive na carência, sobre o saldo antes da parcela (percentual) ou "
                    + "em valor fixo. Não entra no valor financiado nem na base do IOF, e entra no CET.");
    public static final Premissa TARIFAS = new Premissa("tarifas",
            "Tarifas à vista saem do valor liberado; tarifas incorporadas entram no valor financiado. Todas entram no "
                    + "CET. Os nomes e valores são os informados no pedido.");
    public static final Premissa CARENCIA = new Premissa("carencia",
            "Na carência, não há amortização. Com juros pagos, a parcela é só juros (e seguro); com juros incorporados, "
                    + "os juros são somados ao saldo, e a amortização começa sobre o saldo do fim da carência.");
    public static final Premissa PAGAMENTOS_EXTRAS = new Premissa("pagamentos-extras",
            "Cada pagamento extra é feito depois da parcela indicada. Reduzir o prazo mantém o valor de referência do "
                    + "trecho (a prestação no Price, a amortização no SAC); reduzir a parcela recalcula esse valor sobre "
                    + "o novo saldo, com as parcelas que faltam. Um pagamento maior que o saldo quita a operação, e o "
                    + "excedente não é usado. A economia de juros compara com a mesma simulação sem pagamentos extras.");
    public static final Premissa TAXA_SELIC = new Premissa("taxa-referencia",
            "A meta Selic é a taxa básica definida pelo Copom, publicada pelo Banco Central (SGS 432) e obtida do "
                    + "serviço de séries do laboratório (E2). Não é a taxa que o consumidor obteria numa operação real. "
                    + "O spread informado é somado à taxa anual, e a soma vira mensal por equivalência composta.");
    public static final Premissa TAXA_MEDIA = new Premissa("taxa-referencia",
            "A taxa média de mercado é a média das novas operações de crédito da modalidade no mês de referência, "
                    + "ponderada pelas concessões, publicada pelo Banco Central (SGS) e obtida do serviço de séries do "
                    + "laboratório (E2). Não é a taxa que o consumidor obteria numa operação real. O spread informado é "
                    + "somado à taxa anual.");
    public static final Premissa SEM_CORRECAO = new Premissa("sem-correcao-monetaria",
            "A simulação é prefixada: não aplica correção monetária (TR, IPCA ou outro indexador). Se a taxa média do "
                    + "imobiliário inclui ou não a variação de um indexador não foi verificado na documentação do Banco "
                    + "Central.");
}
