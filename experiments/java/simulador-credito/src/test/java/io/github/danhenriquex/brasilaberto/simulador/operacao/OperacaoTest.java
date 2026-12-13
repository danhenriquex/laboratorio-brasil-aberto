package io.github.danhenriquex.brasilaberto.simulador.operacao;

import static com.github.tomakehurst.wiremock.client.WireMock.aResponse;
import static com.github.tomakehurst.wiremock.client.WireMock.any;
import static com.github.tomakehurst.wiremock.client.WireMock.anyUrl;
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import com.github.tomakehurst.wiremock.http.Fault;
import io.github.danhenriquex.brasilaberto.simulador.apoio.RelogioFalso;
import io.github.danhenriquex.brasilaberto.simulador.apoio.SeriesSimulado;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.micrometer.metrics.test.autoconfigure.AutoConfigureMetrics;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.http.MediaType;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Saúde, métricas, correlação e registro (US7, T051). Contexto novo por teste: as métricas acumulam. */
@AutoConfigureMetrics
@SpringBootTest(properties = "simulador.prazo-series-s=0.3")
@Import(OperacaoTest.Relogio.class)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
class OperacaoTest {

    static final SeriesSimulado E2 = new SeriesSimulado();
    static final JsonMapper JSON = JsonMapper.builder().build();
    static final String SELIC = "/v1/indicadores/atuais";
    static final String VEICULOS = "/v1/series/20749/observacoes";

    @DynamicPropertySource
    static void e2(DynamicPropertyRegistry registro) {
        registro.add("simulador.series-url", E2::url);
    }

    @TestConfiguration
    static class Relogio {
        @Bean
        @Primary
        RelogioFalso relogioFalso() {
            return new RelogioFalso();
        }
    }

    @Autowired WebApplicationContext contexto;
    @Autowired FiltroCorrelacao filtro;

    MockMvc mvc;
    ListAppender<ILoggingEvent> linhas;
    Logger logger;

    @BeforeEach
    void montar() {
        E2.limpar();
        mvc = MockMvcBuilders.webAppContextSetup(contexto).addFilters(filtro).build();
        logger = (Logger) LoggerFactory.getLogger(RegistroPedidos.LOGGER);
        linhas = new ListAppender<>();
        linhas.start();
        logger.addAppender(linhas);
    }

    @AfterEach
    void desmontar() {
        logger.detachAppender(linhas);
    }

    static String pedido(String taxa) {
        return """
                {"valor": "20000.00", "prazo_meses": 24, "sistema": "price", "data_contratacao": "2026-12-14",
                 "taxa": %s,
                 "tarifas": [{"nome": "Tarifa secreta de cadastro", "valor": "123.45", "forma_pagamento": "a_vista"}]}"""
                .formatted(taxa);
    }

    MvcResult simular(String corpo, String... correlacao) throws Exception {
        var pedido = post("/v1/simulacoes").contentType(MediaType.APPLICATION_JSON).content(corpo);
        if (correlacao.length > 0) {
            pedido.header("X-Correlation-Id", correlacao[0]);
        }
        return mvc.perform(pedido).andReturn();
    }

    List<JsonNode> registros() {
        return List.copyOf(linhas.list).stream().map(e -> JSON.readTree(e.getFormattedMessage())).toList();
    }

    @Test
    void cenario1HealthSemConsultarOE2() throws Exception {
        E2.servidor().stubFor(any(anyUrl()).willReturn(aResponse().withFault(Fault.CONNECTION_RESET_BY_PEER)));
        long inicio = System.nanoTime();
        MvcResult r = mvc.perform(get("/health")).andReturn();
        assertThat(r.getResponse().getStatus()).isEqualTo(200);
        assertThat((System.nanoTime() - inicio) / 1e6).isLessThan(1_000);
        assertThat(E2.pedidosTotais()).isZero();
    }

    @Test
    void cenario2MetricasComOsNomesDoContrato() throws Exception {
        E2.responderArquivo(SELIC, 200, "indicadores-atuais.json");
        E2.responderArquivo(VEICULOS, 502, "problema-502.json");
        assertThat(simular(pedido("{\"forma\": \"selic\"}")).getResponse().getStatus()).isEqualTo(200); // falta
        assertThat(simular(pedido("{\"forma\": \"selic\", \"spread\": \"1\"}")).getResponse().getStatus()).isEqualTo(200); // acerto
        assertThat(simular("{\"valor\": \"1\"}").getResponse().getStatus()).isEqualTo(400);
        assertThat(simular(pedido("{\"forma\": \"media_mercado\", \"modalidade\": \"veiculos-pf\"}")).getResponse().getStatus())
                .isEqualTo(502);

        MvcResult r = mvc.perform(get("/metrics")).andReturn();
        assertThat(r.getResponse().getStatus()).isEqualTo(200);
        assertThat(r.getResponse().getContentType()).startsWith("text/plain");
        String texto = r.getResponse().getContentAsString();
        assertThat(texto).contains(
                "simulador_credito_pedidos_total{rota=\"/v1/simulacoes\",status=\"200\"} 2.0",
                "simulador_credito_pedidos_total{rota=\"/v1/simulacoes\",status=\"400\"} 1.0",
                "simulador_credito_pedidos_total{rota=\"/v1/simulacoes\",status=\"502\"} 1.0",
                "simulador_credito_cache_total{chave=\"selic\",resultado=\"falta\"} 1.0",
                "simulador_credito_cache_total{chave=\"selic\",resultado=\"acerto\"} 1.0",
                "simulador_credito_erros_total{tipo=\"entrada-invalida\"} 1.0",
                "simulador_credito_erros_total{tipo=\"fonte-indisponivel\"} 1.0");
        assertThat(contagem(texto, "simulador_credito_calculo_segundos_count\\{rota=\"/v1/simulacoes\"\\}")).isGreaterThanOrEqualTo(2);
        assertThat(contagem(texto, "simulador_credito_series_duracao_segundos_count")).isGreaterThanOrEqualTo(1);
        // nenhum nome ganhou sufixo de unidade do Micrometer
        assertThat(texto).doesNotContain("simulador_credito_calculo_segundos_seconds", "simulador_credito_series_duracao_segundos_seconds");
    }

    @Test
    void rotaInexistenteNaoMultiplicaSeries() throws Exception {
        for (int i = 0; i < 3; i++) {
            mvc.perform(get("/nada/" + i));
        }
        String texto = mvc.perform(get("/metrics")).andReturn().getResponse().getContentAsString();
        assertThat(texto).contains("simulador_credito_pedidos_total{rota=\"nao-encontrado\",status=\"404\"} 3.0");
        assertThat(texto).doesNotContain("/nada/");
    }

    static double contagem(String texto, String nome) {
        Matcher m = Pattern.compile("^" + nome + " ([0-9.]+)$", Pattern.MULTILINE).matcher(texto);
        assertThat(m.find()).as(nome).isTrue();
        return Double.parseDouble(m.group(1));
    }

    @Test
    void cenario3CorrelacaoEnviadaChegaAoRegistroEAoE2() throws Exception {
        E2.responderArquivo(SELIC, 200, "indicadores-atuais.json");
        MvcResult r = simular(pedido("{\"forma\": \"selic\"}"), "pedido-e5-1");
        assertThat(r.getResponse().getHeader("X-Correlation-Id")).isEqualTo("pedido-e5-1");
        assertThat(E2.pedidos(SELIC).getFirst().getHeader("X-Correlation-Id")).isEqualTo("pedido-e5-1");
        JsonNode linha = registros().getLast();
        assertThat(linha.get("correlacao_id").asString()).isEqualTo("pedido-e5-1");
        assertThat(linha.get("metodo").asString()).isEqualTo("POST");
        assertThat(linha.get("rota").asString()).isEqualTo("/v1/simulacoes");
        assertThat(linha.get("status").asInt()).isEqualTo(200);
        assertThat(linha.get("consultou_series").asBoolean()).isTrue();
        assertThat(linha.get("series_ms").isNumber()).isTrue();
        assertThat(linha.get("calculo_ms").isNumber()).isTrue();
        assertThat(linha.get("cache").asString()).isEqualTo("falta");
    }

    @Test
    void cenario3SemCorrelacaoOUuidGeradoApareceNosTres() throws Exception {
        E2.responderArquivo(SELIC, 200, "indicadores-atuais.json");
        MvcResult r = simular(pedido("{\"forma\": \"selic\"}"));
        String gerada = r.getResponse().getHeader("X-Correlation-Id");
        assertThat(gerada).matches("[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}");
        assertThat(E2.pedidos(SELIC).getFirst().getHeader("X-Correlation-Id")).isEqualTo(gerada);
        assertThat(registros().getLast().get("correlacao_id").asString()).isEqualTo(gerada);
    }

    @Test
    void registroSemValoresDoPedidoNemIp() throws Exception {
        MvcResult r = simular(pedido("{\"forma\": \"informada\", \"valor\": \"1.987654\", \"periodo\": \"mensal\"}"), "sem-dados");
        assertThat(r.getResponse().getStatus()).isEqualTo(200);
        JsonNode linha = registros().getLast();
        assertThat(linha.get("consultou_series").asBoolean()).isFalse();
        assertThat(linha.get("cache").isNull()).isTrue();
        String texto = linha.toString();
        assertThat(texto).doesNotContain("20000", "1.987654", "Tarifa secreta", "123.45", "127.0.0.1", "localhost");
        assertThat(linha.propertyNames()).containsExactlyInAnyOrder("momento", "nivel", "correlacao_id", "metodo", "rota",
                "status", "duracao_ms", "calculo_ms", "consultou_series", "series_ms", "cache");
    }
}
