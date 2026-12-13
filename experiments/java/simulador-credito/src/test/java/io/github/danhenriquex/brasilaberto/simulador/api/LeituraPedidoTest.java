package io.github.danhenriquex.brasilaberto.simulador.api;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.catchThrowableOfType;

import io.github.danhenriquex.brasilaberto.simulador.apoio.RelogioFalso;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.Periodo;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.Sistema;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.TaxaInformada;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.Tomador;
import io.github.danhenriquex.brasilaberto.simulador.erros.EntradaInvalida;
import java.time.LocalDate;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.ValueSource;

/** Leitura do corpo cru e validação de todos os campos antes do cálculo (FR-029, FR-031; data-model). */
class LeituraPedidoTest {

    private final LeitorPedido leitor = new LeitorPedido(new RelogioFalso());

    static final String TAXA = "\"taxa\": {\"forma\": \"informada\", \"valor\": \"1.99\", \"periodo\": \"mensal\"}";

    static String pedido(String extra) {
        return "{\"valor\": \"1290.00\", \"prazo_meses\": 4, \"sistema\": \"price\", " + TAXA + (extra.isEmpty() ? "" : ", " + extra) + "}";
    }

    private Map<String, String> erros(String corpo) {
        EntradaInvalida erro = catchThrowableOfType(EntradaInvalida.class, () -> leitor.lerSimulacao(corpo));
        assertThat(erro).as("devia recusar: " + corpo).isNotNull();
        return erro.erros().stream().collect(Collectors.toMap(EntradaInvalida.Erro::campo, EntradaInvalida.Erro::mensagem, (a, b) -> a + " | " + b));
    }

    @Test
    void pedidoMinimo() {
        Pedido p = leitor.lerSimulacao(pedido(""));
        assertThat(p.valor()).hasToString("1290.00");
        assertThat(p.prazoMeses()).isEqualTo(4);
        assertThat(p.sistema()).isEqualTo(Sistema.PRICE);
        assertThat(p.tomador()).isEqualTo(Tomador.PESSOA_FISICA);
        assertThat(p.dataContratacao()).isEqualTo(LocalDate.of(2026, 12, 13)); // hoje em São Paulo
        assertThat(p.taxa()).isEqualTo(new TaxaInformada(new java.math.BigDecimal("1.99"), Periodo.MENSAL));
        assertThat(p.tarifas()).isEmpty();
        assertThat(p.pagamentosExtras()).isEmpty();
    }

    @Test
    void numerosJsonLidosPeloTexto() {
        Pedido p = leitor.lerSimulacao("{\"valor\": 1290.1, \"prazo_meses\": 4, \"sistema\": \"sac\", "
                + "\"taxa\": {\"forma\": \"informada\", \"valor\": 0.1, \"periodo\": \"mensal\"}}");
        assertThat(p.valor()).hasToString("1290.10");
        assertThat(((TaxaInformada) p.taxa()).valor()).hasToString("0.1");
    }

    @ParameterizedTest
    @ValueSource(strings = {"", "   ", "nada", "[1, 2]", "\"texto\"", "{\"valor\": ", "{\"valor\": \"1.00\", \"valor\": \"2.00\"}"})
    void corpoIlegivel(String corpo) {
        assertThat(erros(corpo)).containsKey("");
    }

    @Test
    void todosOsCamposRecusadosVemJuntos() {
        Map<String, String> e = erros("{\"valor\": \"-1\", \"prazo_meses\": 0, \"sistema\": \"xyz\", \"taxa\": {}}");
        assertThat(e).containsOnlyKeys("valor", "prazo_meses", "sistema", "taxa");
        assertThat(e.get("valor")).contains("100.00").contains("100000000.00");
        assertThat(e.get("prazo_meses")).contains("1 a 600");
        assertThat(e.get("sistema")).contains("sac").contains("price");
        assertThat(e.get("taxa")).contains("informada");
    }

    @Test
    void campoDesconhecidoERecusado() {
        assertThat(erros(pedido("\"cpf\": \"123\""))).containsOnlyKeys("cpf");
        assertThat(erros(pedido("\"taxa_extra\": 1"))).containsKey("taxa_extra");
    }

    @ParameterizedTest
    @CsvSource(delimiter = ';', value = {
        "\"valor\": \"99.99\";valor", "\"valor\": \"100000000.01\";valor", "\"valor\": \"1.005\";valor",
        "\"valor\": true;valor", "\"prazo_meses\": 601;prazo_meses", "\"prazo_meses\": 1.5;prazo_meses",
        "\"prazo_meses\": \"12\";prazo_meses"})
    void limitesDaUs1(String trecho, String campo) {
        String corpo = "{\"valor\": \"1290.00\", \"prazo_meses\": 4, \"sistema\": \"price\", " + TAXA + "}";
        String chave = trecho.substring(0, trecho.indexOf(':'));
        corpo = corpo.replaceFirst(java.util.regex.Pattern.quote(chave) + ": [^,]+", java.util.regex.Matcher.quoteReplacement(trecho));
        assertThat(erros(corpo)).containsOnlyKeys(campo);
    }

    @ParameterizedTest
    @ValueSource(strings = {"1999-12-31", "2027-12-14", "2026-02-30", "13/12/2026", "2026-1-1"})
    void dataForaDaFaixa(String data) {
        assertThat(erros(pedido("\"data_contratacao\": \"" + data + "\""))).containsOnlyKeys("data_contratacao");
    }

    @Test
    void dataNosLimites() {
        assertThat(leitor.lerSimulacao(pedido("\"data_contratacao\": \"2000-01-01\"")).dataContratacao()).isEqualTo("2000-01-01");
        assertThat(leitor.lerSimulacao(pedido("\"data_contratacao\": \"2027-12-13\"")).dataContratacao()).isEqualTo("2027-12-13");
    }

    @ParameterizedTest
    @CsvSource(delimiter = ';', value = {
        "{\"forma\": \"informada\", \"valor\": \"-0.1\", \"periodo\": \"mensal\"};taxa.valor",
        "{\"forma\": \"informada\", \"valor\": \"30.000001\", \"periodo\": \"mensal\"};taxa.valor",
        "{\"forma\": \"informada\", \"valor\": \"2300\", \"periodo\": \"anual\"};taxa.valor",
        "{\"forma\": \"informada\", \"valor\": \"1.0000001\", \"periodo\": \"mensal\"};taxa.valor",
        "{\"forma\": \"informada\", \"valor\": \"1\", \"periodo\": \"diario\"};taxa.periodo",
        "{\"forma\": \"informada\", \"valor\": \"1\"};taxa.periodo",
        "{\"forma\": \"informada\", \"valor\": \"1\", \"periodo\": \"mensal\", \"modalidade\": \"veiculos-pf\"};taxa.modalidade",
        "{\"forma\": \"selic\", \"modalidade\": \"veiculos-pf\"};taxa.modalidade",
        "{\"forma\": \"media_mercado\", \"modalidade\": \"xyz\"};taxa.modalidade",
        "{\"forma\": \"media_mercado\", \"modalidade\": \"capital-giro-pj\"};taxa.modalidade",
        "{\"forma\": \"cdi\"};taxa",
        "\"1.99\";taxa"})
    void regrasDaTaxa(String taxa, String campo) {
        String corpo = "{\"valor\": \"1290.00\", \"prazo_meses\": 4, \"sistema\": \"price\", \"taxa\": " + taxa + "}";
        assertThat(erros(corpo)).containsOnlyKeys(campo);
    }

    @Test
    void taxaNoLimite() {
        leitor.lerSimulacao("{\"valor\": \"1290.00\", \"prazo_meses\": 4, \"sistema\": \"price\", "
                + "\"taxa\": {\"forma\": \"informada\", \"valor\": \"30\", \"periodo\": \"mensal\"}}");
        leitor.lerSimulacao("{\"valor\": \"1290.00\", \"prazo_meses\": 4, \"sistema\": \"price\", "
                + "\"taxa\": {\"forma\": \"informada\", \"valor\": \"0\", \"periodo\": \"anual\"}}");
    }

    @Test
    void modalidadeDeOutroTomadorERecusadaComMensagem() {
        Map<String, String> e = erros("{\"valor\": \"1290.00\", \"prazo_meses\": 4, \"sistema\": \"price\", "
                + "\"taxa\": {\"forma\": \"media_mercado\", \"modalidade\": \"capital-giro-pj\"}}");
        assertThat(e.get("taxa.modalidade")).contains("pessoa_juridica").contains("pessoa_fisica");
        assertThat(erros("{\"valor\": \"1290.00\", \"prazo_meses\": 4, \"sistema\": \"price\", "
                + "\"taxa\": {\"forma\": \"media_mercado\", \"modalidade\": \"xyz\"}}").get("taxa.modalidade")).contains("veiculos-pf");
    }

    @Test
    void comparacaoNaoAceitaSistema() {
        String corpo = "{\"valor\": \"1290.00\", \"prazo_meses\": 4, " + TAXA + "}";
        assertThat(leitor.lerComparacao(corpo).sistema()).isNull();
        EntradaInvalida erro = catchThrowableOfType(EntradaInvalida.class, () -> leitor.lerComparacao(pedido("")));
        assertThat(erro.erros()).extracting(EntradaInvalida.Erro::campo).containsExactly("sistema");
    }

    @Test
    void errosVemNaOrdemDosCampos() {
        EntradaInvalida erro = catchThrowableOfType(EntradaInvalida.class,
                () -> leitor.lerSimulacao("{\"prazo_meses\": 0, \"taxa\": {}}"));
        assertThat(erro.erros()).extracting(EntradaInvalida.Erro::campo).isEqualTo(List.of("valor", "prazo_meses", "sistema", "taxa"));
    }

    // --- US3: tomador, IOF, seguro e tarifas (T030) ---

    @ParameterizedTest
    @CsvSource(delimiter = ';', value = {
        "\"tomador\": \"empresa\";tomador",
        "\"iof\": {};iof.forma_pagamento",
        "\"iof\": {\"forma_pagamento\": \"parcelado\"};iof.forma_pagamento",
        "\"iof\": {\"forma_pagamento\": \"a_vista\", \"isento\": \"sim\"};iof.isento",
        "\"iof\": {\"forma_pagamento\": \"a_vista\", \"aliquota\": 1};iof.aliquota",
        "\"iof\": \"a_vista\";iof",
        "\"seguro\": {\"tipo\": \"vida\", \"valor\": \"1\"};seguro.tipo",
        "\"seguro\": {\"tipo\": \"fixo\", \"valor\": \"0.00\"};seguro.valor",
        "\"seguro\": {\"tipo\": \"fixo\", \"valor\": \"100000.01\"};seguro.valor",
        "\"seguro\": {\"tipo\": \"percentual_saldo\", \"valor\": \"5.000001\"};seguro.valor",
        "\"seguro\": {\"tipo\": \"percentual_saldo\", \"valor\": \"0\"};seguro.valor",
        "\"seguro\": {\"tipo\": \"fixo\"};seguro.valor",
        "\"tarifas\": {};tarifas",
        "\"tarifas\": [{\"nome\": \"   \", \"valor\": \"10\", \"forma_pagamento\": \"a_vista\"}];tarifas[0].nome",
        "\"tarifas\": [{\"nome\": \"x\", \"valor\": \"0\", \"forma_pagamento\": \"a_vista\"}];tarifas[0].valor",
        "\"tarifas\": [{\"nome\": \"x\", \"valor\": \"1000000.01\", \"forma_pagamento\": \"a_vista\"}];tarifas[0].valor",
        "\"tarifas\": [{\"nome\": \"x\", \"valor\": \"10\", \"forma_pagamento\": \"incorporado\"}];tarifas[0].forma_pagamento",
        "\"tarifas\": [{\"nome\": \"x\", \"valor\": \"10\", \"forma_pagamento\": \"a_vista\", \"id\": 1}];tarifas[0].id",
        "\"tarifas\": [{\"nome\": \"x\", \"valor\": \"1290.00\", \"forma_pagamento\": \"a_vista\"}];tarifas"})
    void regrasDosCustos(String trecho, String campo) {
        assertThat(erros(pedido(trecho))).containsOnlyKeys(campo);
    }

    @Test
    void nomeDaTarifaComMaisDe60CaracteresERecusado() {
        String nome = "x".repeat(61);
        assertThat(erros(pedido("\"tarifas\": [{\"nome\": \"" + nome + "\", \"valor\": \"10\", \"forma_pagamento\": \"a_vista\"}]")))
                .containsOnlyKeys("tarifas[0].nome");
        Pedido p = leitor.lerSimulacao(pedido("\"tarifas\": [{\"nome\": \"  Cadastro  \", \"valor\": \"10\", \"forma_pagamento\": \"a_vista\"}, "
                + "{\"nome\": \"Cadastro\", \"valor\": \"5\", \"forma_pagamento\": \"incorporada\"}]"));
        assertThat(p.tarifas()).extracting(Pedido.TarifaPedido::nome).containsExactly("Cadastro", "Cadastro");
    }

    @Test
    void maisDeDezTarifasERecusado() {
        String tarifa = "{\"nome\": \"t\", \"valor\": \"1\", \"forma_pagamento\": \"incorporada\"}";
        assertThat(erros(pedido("\"tarifas\": [" + String.join(", ", java.util.Collections.nCopies(11, tarifa)) + "]"))).containsOnlyKeys("tarifas");
    }

    @Test
    void iofIsentoNaoPedeFormaNemData() {
        Pedido p = leitor.lerSimulacao(pedido("\"iof\": {\"isento\": true}, \"data_contratacao\": \"2010-01-01\""));
        assertThat(p.iof().isento()).isTrue();
    }

    @Test
    void iofForaDoPeriodoCobertoOuNaoOferecido() {
        assertThat(erros(pedido("\"iof\": {\"forma_pagamento\": \"a_vista\"}, \"data_contratacao\": \"2021-06-01\"")).get("data_contratacao"))
                .contains("2022-01-01");
        assertThat(erros(pedido("\"iof\": {\"forma_pagamento\": \"a_vista\"}, \"tomador\": \"pessoa_juridica\", "
                + "\"data_contratacao\": \"2025-06-15\"")).get("data_contratacao")).contains("não é oferecido");
        // sem IOF, a mesma data é aceita
        leitor.lerSimulacao(pedido("\"tomador\": \"pessoa_juridica\", \"data_contratacao\": \"2025-06-15\""));
    }

    // --- US5: carência (T046, cenário 3) ---

    @ParameterizedTest
    @CsvSource(delimiter = ';', value = {
        "\"carencia\": {\"meses\": 0, \"juros\": \"pagos\"};carencia.meses",
        "\"carencia\": {\"meses\": 61, \"juros\": \"pagos\"};carencia.meses",
        "\"carencia\": {\"meses\": 4, \"juros\": \"pagos\"};carencia.meses",
        "\"carencia\": {\"meses\": 2, \"juros\": \"capitalizados\"};carencia.juros",
        "\"carencia\": {\"meses\": 2};carencia.juros",
        "\"carencia\": {\"juros\": \"pagos\"};carencia.meses",
        "\"carencia\": {\"meses\": 1.5, \"juros\": \"pagos\"};carencia.meses",
        "\"carencia\": {\"meses\": 2, \"juros\": \"pagos\", \"tipo\": 1};carencia.tipo",
        "\"carencia\": 3;carencia"})
    void regrasDaCarencia(String trecho, String campo) {
        assertThat(erros(pedido(trecho))).containsOnlyKeys(campo);
    }

    @Test
    void carenciaNosLimites() {
        Pedido p = leitor.lerSimulacao(pedido("\"carencia\": {\"meses\": 3, \"juros\": \"incorporados\"}"));
        assertThat(p.carencia()).isEqualTo(new Pedido.CarenciaPedido(3, Pedido.JurosCarencia.INCORPORADOS));
        Pedido longo = leitor.lerSimulacao("{\"valor\": \"1290.00\", \"prazo_meses\": 120, \"sistema\": \"sac\", " + TAXA
                + ", \"carencia\": {\"meses\": 60, \"juros\": \"pagos\"}}");
        assertThat(longo.carencia().meses()).isEqualTo(60);
    }

    // --- US6: pagamentos extras (T049, cenário 4) ---

    @ParameterizedTest
    @CsvSource(delimiter = ';', value = {
        "\"pagamentos_extras\": [{\"mes\": 0, \"valor\": \"10.00\", \"efeito\": \"reduzir_prazo\"}];pagamentos_extras[0].mes",
        "\"pagamentos_extras\": [{\"mes\": 4, \"valor\": \"10.00\", \"efeito\": \"reduzir_prazo\"}];pagamentos_extras[0].mes",
        "\"pagamentos_extras\": [{\"mes\": 2, \"valor\": \"0.00\", \"efeito\": \"reduzir_prazo\"}];pagamentos_extras[0].valor",
        "\"pagamentos_extras\": [{\"mes\": 2, \"valor\": \"-10.00\", \"efeito\": \"reduzir_prazo\"}];pagamentos_extras[0].valor",
        "\"pagamentos_extras\": [{\"mes\": 2, \"valor\": \"10.00\", \"efeito\": \"quitar\"}];pagamentos_extras[0].efeito",
        "\"pagamentos_extras\": [{\"mes\": 2, \"valor\": \"10.00\"}];pagamentos_extras[0].efeito",
        "\"pagamentos_extras\": [{\"mes\": 2, \"valor\": \"10.00\", \"efeito\": \"reduzir_prazo\", \"data\": 1}];pagamentos_extras[0].data",
        "\"pagamentos_extras\": [{\"mes\": 1, \"valor\": \"10.00\", \"efeito\": \"reduzir_prazo\"}, {\"mes\": 1, \"valor\": \"5.00\", \"efeito\": \"reduzir_parcela\"}];pagamentos_extras[1].mes",
        "\"pagamentos_extras\": {\"mes\": 1};pagamentos_extras",
        "\"carencia\": {\"meses\": 2, \"juros\": \"pagos\"}, \"pagamentos_extras\": [{\"mes\": 2, \"valor\": \"10.00\", \"efeito\": \"reduzir_prazo\"}];pagamentos_extras[0].mes",
        "\"carencia\": {\"meses\": 2, \"juros\": \"pagos\"}, \"pagamentos_extras\": [{\"mes\": 6, \"valor\": \"10.00\", \"efeito\": \"reduzir_prazo\"}];pagamentos_extras[0].mes"})
    void regrasDosPagamentosExtras(String trecho, String campo) {
        assertThat(erros(pedido(trecho))).containsOnlyKeys(campo);
    }

    @Test
    void pagamentosExtrasNosLimites() {
        Pedido p = leitor.lerSimulacao(pedido("\"carencia\": {\"meses\": 2, \"juros\": \"pagos\"}, \"pagamentos_extras\": ["
                + "{\"mes\": 3, \"valor\": \"0.01\", \"efeito\": \"reduzir_prazo\"}, {\"mes\": 5, \"valor\": \"99999.99\", \"efeito\": \"reduzir_parcela\"}]"));
        assertThat(p.pagamentosExtras()).extracting(Pedido.PagamentoExtraPedido::mes).containsExactly(3, 5);
        String muitos = String.join(", ", java.util.stream.IntStream.rangeClosed(1, 121)
                .mapToObj(m -> "{\"mes\": " + m + ", \"valor\": \"1.00\", \"efeito\": \"reduzir_prazo\"}").toList());
        assertThat(erros("{\"valor\": \"1290.00\", \"prazo_meses\": 200, \"sistema\": \"sac\", " + TAXA
                + ", \"pagamentos_extras\": [" + muitos + "]}")).containsOnlyKeys("pagamentos_extras");
    }

    @Test
    void prazoDeUmMesNaoAceitaPagamentoExtra() {
        assertThat(erros("{\"valor\": \"1290.00\", \"prazo_meses\": 1, \"sistema\": \"sac\", " + TAXA
                + ", \"pagamentos_extras\": [{\"mes\": 1, \"valor\": \"10.00\", \"efeito\": \"reduzir_prazo\"}]}"))
                .containsOnlyKeys("pagamentos_extras[0].mes");
    }

    // --- Limites configurados (FR-030, T062) ---

    @Test
    void limitesTrocadosValemNaLeitura() {
        var limites = new io.github.danhenriquex.brasilaberto.simulador.dominio.Limites(new java.math.BigDecimal("50.00"),
                new java.math.BigDecimal("5000.00"), 12, new java.math.BigDecimal("0.05"), 2, 1, 1, 2, 6);
        var restrito = new LeitorPedido(new RelogioFalso(), limites);
        EntradaInvalida erro = catchThrowableOfType(EntradaInvalida.class, () -> restrito.lerSimulacao(
                "{\"valor\": \"5000.01\", \"prazo_meses\": 13, \"sistema\": \"price\", "
                + "\"taxa\": {\"forma\": \"informada\", \"valor\": \"5.1\", \"periodo\": \"mensal\"}, "
                + "\"carencia\": {\"meses\": 3, \"juros\": \"pagos\"}, "
                + "\"tarifas\": [{\"nome\": \"a\", \"valor\": \"1\", \"forma_pagamento\": \"a_vista\"}, {\"nome\": \"b\", \"valor\": \"1\", \"forma_pagamento\": \"a_vista\"}], "
                + "\"pagamentos_extras\": [{\"mes\": 1, \"valor\": \"1\", \"efeito\": \"reduzir_prazo\"}, {\"mes\": 2, \"valor\": \"1\", \"efeito\": \"reduzir_prazo\"}]}"));
        Map<String, String> e = erro.erros().stream().collect(Collectors.toMap(EntradaInvalida.Erro::campo, EntradaInvalida.Erro::mensagem));
        assertThat(e).containsOnlyKeys("valor", "prazo_meses", "taxa.valor", "carencia.meses", "tarifas", "pagamentos_extras");
        assertThat(e.get("valor")).contains("50.00").contains("5000.00");
        assertThat(e.get("prazo_meses")).contains("12");
        assertThat(e.get("taxa.valor")).contains("5% ao mês");
        assertThat(e.get("tarifas")).contains("até 1 tarifa");
        assertThat(e.get("pagamentos_extras")).contains("até 1 pagamento");

        Pedido ok = restrito.lerSimulacao("{\"valor\": \"50.00\", \"prazo_meses\": 12, \"sistema\": \"sac\", "
                + "\"taxa\": {\"forma\": \"informada\", \"valor\": \"5\", \"periodo\": \"mensal\"}}");
        assertThat(ok.prazoMeses()).isEqualTo(12);
        // O padrão continua o do R13.
        assertThat(leitor.lerSimulacao(pedido("\"carencia\": {\"meses\": 3, \"juros\": \"pagos\"}")).carencia().meses()).isEqualTo(3);
    }

    // --- Casas decimais configuradas (FR-030, T063) ---

    private static LeitorPedido comCasas(int dinheiro, int taxa) {
        var p = io.github.danhenriquex.brasilaberto.simulador.dominio.Limites.PADRAO;
        return new LeitorPedido(new RelogioFalso(), new io.github.danhenriquex.brasilaberto.simulador.dominio.Limites(
                p.valorMin(), p.valorMax(), p.prazoMax(), p.taxaMensalMax(), p.carenciaMax(), p.tarifasMax(), p.extrasMax(),
                dinheiro, taxa));
    }

    private static Map<String, String> errosDe(LeitorPedido leitor, String corpo) {
        EntradaInvalida erro = catchThrowableOfType(EntradaInvalida.class, () -> leitor.lerSimulacao(corpo));
        assertThat(erro).as("devia recusar: " + corpo).isNotNull();
        return erro.erros().stream().collect(Collectors.toMap(EntradaInvalida.Erro::campo, EntradaInvalida.Erro::mensagem));
    }

    @Test
    void casasTrocadasValemNaLeitura() {
        var inteiro = comCasas(0, 2);
        Map<String, String> e = errosDe(inteiro, "{\"valor\": \"1290.50\", \"prazo_meses\": 4, \"sistema\": \"price\", "
                + "\"taxa\": {\"forma\": \"informada\", \"valor\": \"1.995\", \"periodo\": \"mensal\"}, "
                + "\"tarifas\": [{\"nome\": \"a\", \"valor\": 10.5, \"forma_pagamento\": \"a_vista\"}], "
                + "\"seguro\": {\"tipo\": \"percentual_saldo\", \"valor\": 0.035}}");
        assertThat(e).containsOnlyKeys("valor", "taxa.valor", "tarifas[0].valor", "seguro.valor");
        assertThat(e.get("valor")).isEqualTo("precisa ser um valor em reais com nenhuma casa decimal, como \"1234\"");
        assertThat(e.get("taxa.valor")).isEqualTo("precisa ser uma taxa em percentual com até 2 casas decimais, como \"1.99\"");
        assertThat(e.get("tarifas[0].valor")).isEqualTo("não pode ter casas decimais");
        assertThat(e.get("seguro.valor")).isEqualTo("precisa ter no máximo 2 casas decimais");

        // Dentro das casas aceitas, o pedido passa; o número JSON 10.0 não usa casas.
        Pedido ok = inteiro.lerSimulacao("{\"valor\": \"1290\", \"prazo_meses\": 4, \"sistema\": \"price\", "
                + "\"taxa\": {\"forma\": \"informada\", \"valor\": 1.99, \"periodo\": \"mensal\"}, "
                + "\"tarifas\": [{\"nome\": \"a\", \"valor\": 10.0, \"forma_pagamento\": \"a_vista\"}]}");
        assertThat(ok.valor()).hasToString("1290.00");

        assertThat(errosDe(comCasas(1, 1), pedido("")).get("taxa.valor"))
                .isEqualTo("precisa ser uma taxa em percentual com até 1 casa decimal, como \"1.9\"");
        // O padrão continua o do R13: dinheiro com 2 casas, taxas com 6.
        assertThat(leitor.lerSimulacao(pedido("\"seguro\": {\"tipo\": \"percentual_saldo\", \"valor\": \"0.035125\"}"))).isNotNull();
    }
}
