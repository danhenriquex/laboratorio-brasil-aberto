package io.github.danhenriquex.brasilaberto.simulador.api;

import static com.github.tomakehurst.wiremock.client.WireMock.aResponse;
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

import io.github.danhenriquex.brasilaberto.simulador.apoio.Invariantes;
import io.github.danhenriquex.brasilaberto.simulador.apoio.Repositorio;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Percentual;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Taxas;
import java.math.BigDecimal;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MvcResult;
import tools.jackson.databind.JsonNode;

/** A Selic e as taxas médias pelo E2 simulado, e GET /v1/modalidades (US4, T041). */
class ApiTaxaReferenciaTest extends BaseApiTest {

    static final String SELIC = "/v1/indicadores/atuais";
    static final String VEICULOS = "/v1/series/20749/observacoes";

    static String pedido(String taxa, String extra) {
        return """
                {"valor": "20000.00", "prazo_meses": 24, "sistema": "price", "data_contratacao": "2026-12-14",
                 "taxa": %s%s}""".formatted(taxa, extra);
    }

    MvcResult simular(String corpo) throws Exception {
        return mvc.perform(post("/v1/simulacoes").contentType(MediaType.APPLICATION_JSON).header("X-Correlation-Id", "corr-e5")
                .content(corpo)).andReturn();
    }

    JsonNode simularOk(String corpo) throws Exception {
        JsonNode resposta = Apoio.assertSucesso(simular(corpo), "RespostaSimulacao");
        Invariantes.verificar(resposta.get("dados"));
        return resposta;
    }

    static List<String> campos(JsonNode problema) {
        List<String> campos = new ArrayList<>();
        problema.get("erros").forEach(e -> campos.add(e.get("campo").asString()));
        return campos;
    }

    @Test
    void cenario1SelicComSpread() throws Exception {
        E2.responderArquivo(SELIC, 200, "indicadores-atuais.json");
        JsonNode resposta = simularOk(pedido("{\"forma\": \"selic\", \"spread\": \"0.5\"}", ""));

        JsonNode taxa = resposta.get("dados").get("taxa");
        assertThat(taxa.get("forma").asString()).isEqualTo("selic");
        assertThat(taxa.get("anual").asString()).isEqualTo("15.500000");
        assertThat(taxa.get("mensal").asString())
                .isEqualTo(Percentual.formatarFracao(Taxas.mensalDeAnual(new BigDecimal("0.155"))));
        assertThat(taxa.get("spread").asString()).isEqualTo("0.500000");
        JsonNode referencia = taxa.get("referencia");
        assertThat(referencia.get("tipo").asString()).isEqualTo("selic");
        assertThat(referencia.get("modalidade").isNull()).isTrue();
        assertThat(referencia.get("serie").asString()).isEqualTo("432");
        assertThat(referencia.get("valor").asString()).isEqualTo("15.000000");
        assertThat(referencia.get("data_referencia").asString()).isEqualTo("2026-12-12");

        JsonNode procedencia = resposta.get("meta").get("taxa_referencia");
        assertThat(procedencia.get("fonte").asString()).isEqualTo("Banco Central do Brasil — SGS");
        assertThat(procedencia.get("url_fonte").asString()).contains("bcdata.sgs.432");
        assertThat(procedencia.get("coletado_em").asString()).isEqualTo("2026-12-13T14:45:00.000Z");
        assertThat(procedencia.get("desatualizado").asBoolean()).isFalse();
        JsonNode consulta = procedencia.get("consultas").get(0);
        assertThat(consulta.get("url").asString()).isEqualTo(E2.url() + SELIC);
        assertThat(consulta.get("coletado_em").asString()).isEqualTo("2026-12-13T15:00:00.123Z");
        assertThat(consulta.get("desatualizado").asBoolean()).isFalse();

        assertThat(E2.pedidos(SELIC)).hasSize(1);
        assertThat(E2.pedidos(SELIC).getFirst().getHeader("X-Correlation-Id")).isEqualTo("corr-e5");
    }

    @Test
    void cenario2TaxaMediaDeVeiculosSemSpread() throws Exception {
        E2.responderArquivo(VEICULOS, 200, "observacoes-20749.json");
        JsonNode resposta = simularOk(pedido("{\"forma\": \"media_mercado\", \"modalidade\": \"veiculos-pf\"}", ""));

        JsonNode taxa = resposta.get("dados").get("taxa");
        assertThat(taxa.get("anual").asString()).isEqualTo("26.320000");
        assertThat(taxa.get("spread").asString()).isEqualTo("0.000000");
        JsonNode referencia = taxa.get("referencia");
        assertThat(referencia.get("tipo").asString()).isEqualTo("media_mercado");
        assertThat(referencia.get("modalidade").get("id").asString()).isEqualTo("veiculos-pf");
        assertThat(referencia.get("serie").asString()).isEqualTo("20749");
        assertThat(referencia.get("nome_serie").asString())
                .isEqualTo("Taxa média de juros das operações de crédito com recursos livres - Pessoas físicas - Aquisição de veículos");
        assertThat(referencia.get("valor").asString()).isEqualTo("26.320000");
        assertThat(referencia.get("data_referencia").asString()).isEqualTo("2026-10-01");
        assertThat(resposta.get("meta").get("taxa_referencia").get("url_documentacao").asString())
                .contains("dadosabertos.bcb.gov.br/dataset/20749-");
    }

    @Test
    void cenario3ModalidadeDesconhecida() throws Exception {
        JsonNode problema = Apoio.assertProblema(simular(pedido("{\"forma\": \"media_mercado\", \"modalidade\": \"xyz\"}", "")),
                400, "entrada-invalida");
        assertThat(campos(problema)).contains("taxa.modalidade");
        assertThat(problema.toString()).contains("veiculos-pf", "imobiliario-mercado-pf", "capital-giro-pj");
        assertThat(E2.pedidosTotais()).isZero();
    }

    @Test
    void cenario4DuasFormasOuTomadorErrado() throws Exception {
        JsonNode duas = Apoio.assertProblema(
                simular(pedido("{\"forma\": \"selic\", \"valor\": \"1.5\", \"periodo\": \"mensal\"}", "")), 400, "entrada-invalida");
        assertThat(campos(duas)).anyMatch(c -> c.startsWith("taxa"));
        JsonNode tomador = Apoio.assertProblema(
                simular(pedido("{\"forma\": \"media_mercado\", \"modalidade\": \"capital-giro-pj\"}", ", \"tomador\": \"pessoa_fisica\"")),
                400, "entrada-invalida");
        assertThat(campos(tomador)).contains("taxa.modalidade");
        assertThat(E2.pedidosTotais()).isZero();
    }

    @Test
    void cenario5SpreadQueDeixaATaxaNegativaOuAltaDemais() throws Exception {
        E2.responderArquivo(SELIC, 200, "indicadores-atuais.json");
        JsonNode negativa = Apoio.assertProblema(simular(pedido("{\"forma\": \"selic\", \"spread\": \"-15.5\"}", "")),
                400, "entrada-invalida");
        assertThat(campos(negativa)).containsExactly("taxa.spread");
        JsonNode alta = Apoio.assertProblema(simular(pedido("{\"forma\": \"selic\", \"spread\": \"2300\"}", "")),
                400, "entrada-invalida");
        assertThat(campos(alta)).containsExactly("taxa.spread");
        // Spread negativo que mantém a taxa positiva é aceito.
        simularOk(pedido("{\"forma\": \"selic\", \"spread\": \"-5\"}", ""));
    }

    @Test
    void cenario6FalhasDoE2SemCopia() throws Exception {
        E2.responderArquivo(SELIC, 502, "problema-502.json");
        JsonNode indisponivel = Apoio.assertProblema(simular(pedido("{\"forma\": \"selic\"}", "")), 502, "fonte-indisponivel");
        assertThat(indisponivel.get("detail").asString()).contains("serviço de séries").doesNotContain("corpo-secreto-do-e2");

        E2.responder(VEICULOS, aResponse().withStatus(200).withHeader("Content-Type", "application/json")
                .withBody(Repositorio.recurso("e2/observacoes-20749.json")).withFixedDelay(3_000));
        long inicio = System.nanoTime();
        Apoio.assertProblema(simular(pedido("{\"forma\": \"media_mercado\", \"modalidade\": \"veiculos-pf\"}", "")), 504, "fonte-lenta");
        assertThat(Duration.ofNanos(System.nanoTime() - inicio)).isLessThan(Duration.ofMillis(2_300));

        simularOk(pedido("{\"forma\": \"informada\", \"valor\": \"1.5\", \"periodo\": \"mensal\"}", ""));
    }

    @Test
    void cenario7CopiaVencidaComOE2ForaDoAr() throws Exception {
        E2.responderArquivo(VEICULOS, 200, "observacoes-20749.json");
        String corpo = pedido("{\"forma\": \"media_mercado\", \"modalidade\": \"veiculos-pf\"}", "");
        simularOk(corpo);
        relogio.avancar(Duration.ofHours(2));
        E2.limpar();
        E2.responderArquivo(VEICULOS, 502, "problema-502.json");

        JsonNode procedencia = simularOk(corpo).get("meta").get("taxa_referencia");
        assertThat(procedencia.get("desatualizado").asBoolean()).isTrue();
        assertThat(procedencia.get("coletado_em").asString()).isEqualTo("2026-12-13T14:50:00.000Z");
        JsonNode consulta = procedencia.get("consultas").get(0);
        assertThat(consulta.get("desatualizado").asBoolean()).isTrue();
        assertThat(consulta.get("coletado_em").asString()).isEqualTo("2026-12-13T15:00:00.123Z");
        assertThat(E2.pedidos(VEICULOS)).hasSize(1);
    }

    @Test
    void copiaValidaNaoConsultaDeNovo() throws Exception {
        E2.responderArquivo(SELIC, 200, "indicadores-atuais.json");
        simularOk(pedido("{\"forma\": \"selic\"}", ""));
        relogio.avancar(Duration.ofMinutes(30));
        simularOk(pedido("{\"forma\": \"selic\", \"spread\": \"1\"}", ""));
        assertThat(E2.pedidos(SELIC)).hasSize(1);
    }

    @Test
    void cenario8Premissas() throws Exception {
        E2.responderArquivo(SELIC, 200, "indicadores-atuais.json");
        E2.responderArquivo(VEICULOS, 200, "observacoes-20749.json");
        JsonNode selic = simularOk(pedido("{\"forma\": \"selic\"}", ""));
        assertThat(ApiSimulacaoTest.ids(selic)).contains("taxa-referencia", "sem-correcao-monetaria");
        assertThat(texto(selic, "taxa-referencia")).contains("Selic");
        JsonNode media = simularOk(pedido("{\"forma\": \"media_mercado\", \"modalidade\": \"veiculos-pf\"}", ""));
        assertThat(ApiSimulacaoTest.ids(media)).contains("taxa-referencia", "sem-correcao-monetaria");
        assertThat(texto(media, "taxa-referencia")).contains("taxa média");
    }

    static String texto(JsonNode resposta, String id) {
        for (JsonNode p : resposta.get("meta").get("premissas")) {
            if (p.get("id").asString().equals(id)) {
                return p.get("texto").asString();
            }
        }
        throw new AssertionError("premissa ausente: " + id);
    }

    @Test
    void validacaoTerminaAntesDoE2() throws Exception {
        E2.responderArquivo(SELIC, 200, "indicadores-atuais.json");
        Apoio.assertProblema(simular("""
                {"valor": "20000.00", "prazo_meses": 0, "sistema": "price", "data_contratacao": "2026-12-14",
                 "taxa": {"forma": "selic"}}"""), 400, "entrada-invalida");
        assertThat(E2.pedidosTotais()).isZero();
    }

    @Test
    void comparacaoConsultaOE2UmaVez() throws Exception {
        E2.responderArquivo(SELIC, 200, "indicadores-atuais.json");
        String corpo = """
                {"valor": "20000.00", "prazo_meses": 24, "data_contratacao": "2026-12-14", "taxa": {"forma": "selic"}}""";
        MvcResult r = mvc.perform(post("/v1/simulacoes/comparacao").contentType(MediaType.APPLICATION_JSON).content(corpo)).andReturn();
        JsonNode resposta = Apoio.assertSucesso(r, "RespostaComparacao");
        assertThat(resposta.get("meta").get("taxa_referencia").isNull()).isFalse();
        assertThat(E2.pedidos(SELIC)).hasSize(1);
    }

    @Test
    void modalidadesSemConsultarOE2() throws Exception {
        JsonNode resposta = Apoio.assertSucesso(mvc.perform(get("/v1/modalidades")).andReturn(), "RespostaModalidades");
        JsonNode dados = resposta.get("dados");
        List<String> ids = new ArrayList<>();
        dados.forEach(m -> ids.add(m.get("id").asString()));
        assertThat(ids).containsExactly("selic", "veiculos-pf", "imobiliario-mercado-pf", "imobiliario-regulado-pf",
                "pessoal-nao-consignado-pf", "consignado-inss-pf", "capital-giro-pj");
        assertThat(dados.get(0).get("tomador").isNull()).isTrue();
        assertThat(dados.get(0).get("serie").asString()).isEqualTo("432");
        assertThat(dados.get(1).get("serie").asString()).isEqualTo("20749");
        assertThat(dados.get(1).get("tomador").asString()).isEqualTo("pessoa_fisica");
        assertThat(dados.get(6).get("tomador").asString()).isEqualTo("pessoa_juridica");
        dados.forEach(m -> {
            assertThat(m.get("unidade").asString()).isEqualTo("% a.a.");
            assertThat(m.get("verificacao").asString()).isEqualTo("confirmado");
        });
        assertThat(resposta.get("meta").get("verificado_em").asString()).isEqualTo("2026-12-13");
        assertThat(E2.pedidosTotais()).isZero();
    }
}
