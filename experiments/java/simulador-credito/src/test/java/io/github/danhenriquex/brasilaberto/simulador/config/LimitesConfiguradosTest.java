package io.github.danhenriquex.brasilaberto.simulador.config;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

import io.github.danhenriquex.brasilaberto.simulador.apoio.SeriesSimulado;
import io.github.danhenriquex.brasilaberto.simulador.operacao.FiltroCorrelacao;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.micrometer.metrics.test.autoconfigure.AutoConfigureMetrics;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;

/** Um limite trocado pela variável de ambiente vale no serviço inteiro, sem mudar o código (FR-030, FR-039; T062). */
@AutoConfigureMetrics
@SpringBootTest(properties = {"SIMULADOR_CREDITO_PRAZO_MAX=12", "SIMULADOR_CREDITO_TAXA_MENSAL_MAX=2"})
class LimitesConfiguradosTest {

    static final SeriesSimulado E2 = new SeriesSimulado();

    @DynamicPropertySource
    static void e2(DynamicPropertyRegistry registro) {
        registro.add("simulador.series-url", E2::url);
    }

    @Autowired WebApplicationContext contexto;
    @Autowired FiltroCorrelacao filtro;

    int status(int prazo, String taxa) throws Exception {
        var mvc = MockMvcBuilders.webAppContextSetup(contexto).addFilters(filtro).build();
        return mvc.perform(post("/v1/simulacoes").contentType(MediaType.APPLICATION_JSON).content("""
                {"valor": "1000.00", "prazo_meses": %d, "sistema": "price",
                 "taxa": {"forma": "informada", "valor": "%s", "periodo": "mensal"}}""".formatted(prazo, taxa)))
                .andReturn().getResponse().getStatus();
    }

    @Test
    void limitesDaConfiguracao() throws Exception {
        assertThat(status(12, "2")).isEqualTo(200);
        assertThat(status(13, "1")).isEqualTo(400);
        assertThat(status(12, "2.01")).isEqualTo(400);
    }
}
