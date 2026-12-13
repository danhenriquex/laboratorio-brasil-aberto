package io.github.danhenriquex.brasilaberto.simulador.api;

import io.github.danhenriquex.brasilaberto.simulador.apoio.RelogioFalso;
import io.github.danhenriquex.brasilaberto.simulador.apoio.SeriesSimulado;
import io.github.danhenriquex.brasilaberto.simulador.operacao.FiltroCorrelacao;
import io.github.danhenriquex.brasilaberto.simulador.taxas.CacheTaxas;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.micrometer.metrics.test.autoconfigure.AutoConfigureMetrics;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;

/**
 * Base dos testes de integração: o serviço inteiro (MockMvc) com o E2 simulado pelo WireMock e o relógio falso.
 * O Tomcat também sobe, numa porta livre, para os casos que só ele reproduz.
 */
@AutoConfigureMetrics
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT, properties = "simulador.prazo-series-s=0.3")
@Import(BaseApiTest.Relogio.class)
abstract class BaseApiTest {

    static final SeriesSimulado E2 = new SeriesSimulado();

    @DynamicPropertySource
    static void apontarParaOE2Simulado(DynamicPropertyRegistry registro) {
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

    @Autowired
    WebApplicationContext contexto;

    @Autowired
    FiltroCorrelacao filtro;

    @Autowired
    RelogioFalso relogio;

    @Autowired
    CacheTaxas cacheTaxas;

    @LocalServerPort
    int porta;

    MockMvc mvc;

    @BeforeEach
    void montarBase() {
        E2.limpar();
        relogio.reiniciar();
        cacheTaxas.limpar();
        mvc = MockMvcBuilders.webAppContextSetup(contexto).addFilters(filtro).build();
    }
}
