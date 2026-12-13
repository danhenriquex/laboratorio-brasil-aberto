package io.github.danhenriquex.brasilaberto.simulador.api;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

/** Saúde, correlação e erros genéricos em problem+json (T016). */
@Import(ApiBaseTest.Falha.class)
class ApiBaseTest extends BaseApiTest {

    @RestController
    static class Falha {
        @GetMapping("/v1/_falha_de_teste")
        String falhar() {
            throw new IllegalStateException("segredo interno /etc/passwd");
        }
    }

    @Test
    void healthSemConsultarOE2() throws Exception {
        MvcResult r = mvc.perform(get("/health")).andReturn();
        assertThat(r.getResponse().getStatus()).isEqualTo(200);
        assertThat(r.getResponse().getContentAsString()).isEqualTo("{\"status\":\"ok\"}");
        assertThat(E2.pedidosTotais()).isZero();
    }

    @Test
    void correlacaoValidaVoltaIgual() throws Exception {
        MvcResult r = mvc.perform(get("/health").header("X-Correlation-Id", "teste-123_a.b")).andReturn();
        assertThat(r.getResponse().getHeader("X-Correlation-Id")).isEqualTo("teste-123_a.b");
    }

    @ParameterizedTest
    @ValueSource(strings = {"com espaço", "acentuação", ""})
    void correlacaoInvalidaETrocadaPorUuid(String valor) throws Exception {
        MvcResult r = mvc.perform(get("/health").header("X-Correlation-Id", valor)).andReturn();
        assertThat(UUID.fromString(r.getResponse().getHeader("X-Correlation-Id")).version()).isEqualTo(4);
        MvcResult longo = mvc.perform(get("/health").header("X-Correlation-Id", "x".repeat(65))).andReturn();
        assertThat(UUID.fromString(longo.getResponse().getHeader("X-Correlation-Id")).version()).isEqualTo(4);
        MvcResult ausente = mvc.perform(get("/health")).andReturn();
        assertThat(UUID.fromString(ausente.getResponse().getHeader("X-Correlation-Id")).version()).isEqualTo(4);
    }

    @ParameterizedTest
    @ValueSource(strings = {"/v2/simulacoes", "/nada", "/v1", "/v3/api-docs", "/actuator", "/actuator/health", "/swagger-ui.html"})
    void rotaInexistenteEProblema404(String caminho) throws Exception {
        Apoio.assertProblema(mvc.perform(get(caminho)).andReturn(), 404, "nao-encontrado");
    }

    @Test
    void metodoNaoSuportadoE404ComoNosOutrosServicos() throws Exception {
        Apoio.assertProblema(mvc.perform(post("/health")).andReturn(), 404, "nao-encontrado");
    }

    @Test
    void erroInesperadoVira500SemDetalhesInternos() throws Exception {
        MvcResult r = mvc.perform(get("/v1/_falha_de_teste")).andReturn();
        var corpo = Apoio.assertProblema(r, 500, "erro-interno");
        assertThat(r.getResponse().getContentAsString()).doesNotContain("segredo", "IllegalState", "at io.github", "Exception");
        assertThat(corpo.get("detail").asString()).isEqualTo("erro interno do serviço");
    }

    @Test
    void traceE404SemEco() throws Exception {
        var r = Apoio.pedidoCru(porta, "TRACE", "/health", "X-Correlation-Id: trace-123", "Cookie: segredo=abc");
        assertThat(r.status()).isEqualTo(404);
        assertThat(r.cabecalho("Content-Type")).startsWith("application/problem+json");
        assertThat(r.cabecalho("X-Correlation-Id")).isEqualTo("trace-123");
        assertThat(r.bruto()).doesNotContain("segredo");
    }

    @Test
    void erroDoTomcatAntesDoSpringTambemEProblemJson() throws Exception {
        var r = Apoio.pedidoCru(porta, "GET", "/v1/%ZZ", "X-Correlation-Id: tomcat-1");
        assertThat(r.status()).isEqualTo(400);
        assertThat(r.cabecalho("Content-Type")).startsWith("application/problem+json");
        assertThat(r.cabecalho("X-Correlation-Id")).isEqualTo("tomcat-1");
    }
}
