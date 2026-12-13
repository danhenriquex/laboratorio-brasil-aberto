package io.github.danhenriquex.brasilaberto.simulador.config;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.context.properties.bind.BindException;
import org.springframework.boot.test.context.ConfigDataApplicationContextInitializer;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.boot.validation.autoconfigure.ValidationAutoConfiguration;
import org.springframework.context.annotation.Configuration;

/** Padrões e regras do R14, lidos pelas variáveis SIMULADOR_CREDITO_* (mapeadas no application.properties). */
class ConfiguracaoTest {

    @Configuration
    @EnableConfigurationProperties(Configuracao.class)
    static class Contexto {}

    private final ApplicationContextRunner runner = new ApplicationContextRunner()
            .withInitializer(new ConfigDataApplicationContextInitializer())
            .withConfiguration(AutoConfigurations.of(ValidationAutoConfiguration.class))
            .withUserConfiguration(Contexto.class);

    @Test
    void padroes() {
        runner.run(ctx -> {
            var c = ctx.getBean(Configuracao.class);
            assertThat(c.seriesUrl()).isEqualTo("http://127.0.0.1:8002");
            assertThat(c.prazoSeriesS()).isEqualTo(12.0);
            assertThat(c.validadeS()).isEqualTo(3600.0);
            assertThat(c.host()).isEqualTo("127.0.0.1");
            assertThat(c.porta()).isEqualTo(8005);
            assertThat(ctx.getEnvironment().getProperty("server.address")).isEqualTo("127.0.0.1");
            assertThat(ctx.getEnvironment().getProperty("server.port")).isEqualTo("8005");
        });
    }

    @Test
    void leituraDasVariaveis() {
        runner.withSystemProperties(
                        "SIMULADOR_CREDITO_SERIES_URL=http://127.0.0.1:9002/",
                        "SIMULADOR_CREDITO_PRAZO_SERIES_S=1.5",
                        "SIMULADOR_CREDITO_VALIDADE_S=2",
                        "SIMULADOR_CREDITO_PORTA=8095",
                        "SIMULADOR_CREDITO_HOST=0.0.0.0")
                .run(ctx -> {
                    var c = ctx.getBean(Configuracao.class);
                    assertThat(c.seriesUrl()).isEqualTo("http://127.0.0.1:9002");
                    assertThat(c.prazoSeriesS()).isEqualTo(1.5);
                    assertThat(c.validadeS()).isEqualTo(2.0);
                    assertThat(ctx.getEnvironment().getProperty("server.port")).isEqualTo("8095");
                    assertThat(ctx.getEnvironment().getProperty("server.address")).isEqualTo("0.0.0.0");
                });
    }

    @ParameterizedTest
    @CsvSource({
        "SIMULADOR_CREDITO_PRAZO_SERIES_S,abc", "SIMULADOR_CREDITO_PRAZO_SERIES_S,0", "SIMULADOR_CREDITO_PRAZO_SERIES_S,-1",
        "SIMULADOR_CREDITO_PRAZO_SERIES_S,NaN", "SIMULADOR_CREDITO_PRAZO_SERIES_S,inf", "SIMULADOR_CREDITO_PRAZO_SERIES_S,infinity",
        "SIMULADOR_CREDITO_PRAZO_SERIES_S,Infinity",
        "SIMULADOR_CREDITO_VALIDADE_S,abc", "SIMULADOR_CREDITO_VALIDADE_S,0", "SIMULADOR_CREDITO_VALIDADE_S,-1",
        "SIMULADOR_CREDITO_VALIDADE_S,NaN", "SIMULADOR_CREDITO_VALIDADE_S,inf", "SIMULADOR_CREDITO_VALIDADE_S,Infinity",
        "SIMULADOR_CREDITO_VALIDADE_S,1e300",
        "SIMULADOR_CREDITO_SERIES_URL,ftp://x", "SIMULADOR_CREDITO_PORTA,abc", "SIMULADOR_CREDITO_PORTA,99999",
        "SIMULADOR_CREDITO_PORTA,0"
    })
    void valoresInvalidosImpedemAPartida(String variavel, String valor) {
        runner.withSystemProperties(variavel + "=" + valor).run(ctx -> {
            assertThat(ctx).hasFailed();
            assertThat(cadeia(ctx.getStartupFailure())).anyMatch(BindException.class::isInstance);
            // a mensagem do Spring cita a propriedade e o valor recusado
            assertThat(cadeia(ctx.getStartupFailure()).stream().map(Throwable::getMessage).toList().toString())
                    .contains("simulador.");
        });
    }

    @ParameterizedTest
    @CsvSource({"0.001,0.001", "1000000000,1000000000"})
    void limitesAceitos(String prazo, String validade) {
        runner.withSystemProperties("SIMULADOR_CREDITO_PRAZO_SERIES_S=" + prazo, "SIMULADOR_CREDITO_VALIDADE_S=" + validade)
                .run(ctx -> assertThat(ctx).hasNotFailed());
    }

    private static List<Throwable> cadeia(Throwable erro) {
        List<Throwable> lista = new ArrayList<>();
        for (Throwable atual = erro; atual != null; atual = atual.getCause()) {
            lista.add(atual);
        }
        return lista;
    }
}
