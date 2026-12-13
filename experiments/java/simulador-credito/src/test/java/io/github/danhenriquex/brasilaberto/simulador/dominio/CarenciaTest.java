package io.github.danhenriquex.brasilaberto.simulador.dominio;

import static org.assertj.core.api.Assertions.assertThat;

import io.github.danhenriquex.brasilaberto.simulador.apoio.CasosReferencia;
import io.github.danhenriquex.brasilaberto.simulador.apoio.Simulacoes;
import java.lang.reflect.Method;
import java.lang.reflect.RecordComponent;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Carência com juros pagos ou incorporados (US5, T046; FR-024, FR-025). Os casos de CR/ rodam no MotorCronogramaTest. */
class CarenciaTest {

    static final JsonMapper JSON = JsonMapper.builder().build();

    static JsonNode simular(String sistema, String carencia, String extra) {
        return Simulacoes.dados(JSON.readTree("""
                {"valor": "10000.00", "prazo_meses": 24, "sistema": "%s", "data_contratacao": "2026-03-10",
                 "taxa": {"forma": "informada", "valor": "1.5", "periodo": "mensal"}, "carencia": %s%s}"""
                .formatted(sistema, carencia, extra)));
    }

    static BigDecimal d(JsonNode no) {
        return new BigDecimal(no.asString());
    }

    @Test
    void haTresCasosDeCarenciaPorSistemaUmComIofESeguro() {
        for (String sistema : List.of("price-", "sac-")) {
            var casos = CasosReferencia.todos().stream()
                    .filter(c -> c.nome().startsWith(sistema) && c.pedido().has("carencia")).toList();
            assertThat(casos).as(sistema).hasSizeGreaterThanOrEqualTo(3);
            assertThat(casos).as(sistema).anyMatch(c -> c.pedido().has("iof") && c.pedido().has("seguro"));
            assertThat(casos).as(sistema).anyMatch(c -> c.pedido().get("carencia").get("juros").asString().equals("pagos"));
            assertThat(casos).as(sistema).anyMatch(c -> c.pedido().get("carencia").get("juros").asString().equals("incorporados"));
        }
    }

    @ParameterizedTest
    @ValueSource(strings = {"price", "sac"})
    void cenario1JurosPagos(String sistema) {
        JsonNode dados = simular(sistema, "{\"meses\": 6, \"juros\": \"pagos\"}", "");
        JsonNode parcelas = dados.get("parcelas");
        assertThat(parcelas).hasSize(30);
        assertThat(dados.get("prazo_final_meses").asInt()).isEqualTo(30);
        for (int k = 0; k < 6; k++) {
            JsonNode p = parcelas.get(k);
            assertThat(p.get("carencia").asBoolean()).isTrue();
            assertThat(p.get("amortizacao").asString()).isEqualTo("0.00");
            assertThat(p.get("saldo").asString()).isEqualTo("10000.00");
            assertThat(p.get("juros_pagos")).isEqualTo(p.get("juros"));
            assertThat(p.get("juros").asString()).isEqualTo("150.00");
        }
        for (int k = 6; k < 30; k++) {
            assertThat(parcelas.get(k).get("carencia").asBoolean()).isFalse();
            assertThat(d(parcelas.get(k).get("amortizacao"))).isPositive();
        }
        assertThat(dados.get("totais").get("juros_incorporados").asString()).isEqualTo("0.00");
        assertThat(parcelas.get(29).get("saldo").asString()).isEqualTo("0.00");
        // Sem carência, a 1ª parcela de amortização é a mesma: o trecho começa sobre o mesmo saldo.
        JsonNode sem = Simulacoes.dados(JSON.readTree("""
                {"valor": "10000.00", "prazo_meses": 24, "sistema": "%s", "data_contratacao": "2026-03-10",
                 "taxa": {"forma": "informada", "valor": "1.5", "periodo": "mensal"}}""".formatted(sistema)));
        assertThat(parcelas.get(6).get("amortizacao")).isEqualTo(sem.get("parcelas").get(0).get("amortizacao"));
    }

    @ParameterizedTest
    @ValueSource(strings = {"price", "sac"})
    void cenario2JurosIncorporados(String sistema) {
        JsonNode dados = simular(sistema, "{\"meses\": 6, \"juros\": \"incorporados\"}", "");
        JsonNode parcelas = dados.get("parcelas");
        BigDecimal anterior = new BigDecimal("10000.00");
        BigDecimal somaJuros = BigDecimal.ZERO;
        for (int k = 0; k < 6; k++) {
            JsonNode p = parcelas.get(k);
            assertThat(p.get("carencia").asBoolean()).isTrue();
            assertThat(p.get("juros_pagos").asString()).isEqualTo("0.00");
            assertThat(p.get("valor").asString()).isEqualTo("0.00");
            assertThat(d(p.get("saldo"))).isGreaterThan(anterior).isEqualByComparingTo(anterior.add(d(p.get("juros"))));
            anterior = d(p.get("saldo"));
            somaJuros = somaJuros.add(d(p.get("juros")));
        }
        assertThat(d(dados.get("totais").get("juros_incorporados"))).isEqualByComparingTo(somaJuros);
        assertThat(d(dados.get("totais").get("amortizacao"))).isEqualByComparingTo(new BigDecimal("10000.00").add(somaJuros));
        assertThat(parcelas.get(parcelas.size() - 1).get("saldo").asString()).isEqualTo("0.00");
    }

    /** Cenário 4: o CET desconta todas as parcelas, inclusive as da carência (o fluxo do art. 4º da Res. CMN 4.881). */
    @ParameterizedTest
    @ValueSource(strings = {"pagos", "incorporados"})
    void cenario4CetConsideraACarencia(String juros) {
        JsonNode dados = simular("price", "{\"meses\": 6, \"juros\": \"" + juros + "\"}",
                ", \"seguro\": {\"tipo\": \"fixo\", \"valor\": \"25.00\"}");
        double cet = d(dados.get("cet").get("anual")).doubleValue() / 100;
        double liberado = d(dados.get("valor_liberado")).doubleValue();
        LocalDate inicio = LocalDate.of(2026, 3, 10);
        double todas = 0;
        double semCarencia = 0;
        for (JsonNode p : dados.get("parcelas")) {
            long dias = ChronoUnit.DAYS.between(inicio, LocalDate.parse(p.get("vencimento").asString()));
            double presente = d(p.get("valor")).doubleValue() / Math.pow(1 + cet, dias / 365.0);
            todas += presente;
            if (!p.get("carencia").asBoolean()) {
                semCarencia += presente;
            }
        }
        // O CET sai com 2 casas: o valor presente fecha com o liberado a menos de 0,05%.
        assertThat(Math.abs(todas - liberado) / liberado).isLessThan(0.0005);
        assertThat(Math.abs(semCarencia - liberado) / liberado).isGreaterThan(0.01);
    }

    @Test
    void premissaDeCarencia() {
        var resultado = Simulacoes.SIMULADOR.simular(Simulacoes.pedido(JSON.readTree("""
                {"valor": "10000.00", "prazo_meses": 24, "sistema": "sac",
                 "taxa": {"forma": "informada", "valor": "1.5", "periodo": "mensal"}, "carencia": {"meses": 2, "juros": "pagos"}}""")),
                "t");
        assertThat(resultado.meta().premissas()).extracting(Premissas.Premissa::id).contains("carencia");
    }

    /** FR-008: a carência é tratada pelo motor; Sac e Price não sabem dela. */
    @Test
    void sacEPriceNaoConhecemACarencia() {
        for (Class<?> sistema : List.of(Sac.class, Price.class)) {
            List<Class<?>> tipos = new ArrayList<>();
            Arrays.stream(sistema.getDeclaredFields()).forEach(f -> tipos.add(f.getType()));
            for (Method m : sistema.getDeclaredMethods()) {
                tipos.addAll(Arrays.asList(m.getParameterTypes()));
                tipos.add(m.getReturnType());
            }
            Arrays.stream(sistema.getDeclaredConstructors()).forEach(c -> tipos.addAll(Arrays.asList(c.getParameterTypes())));
            assertThat(tipos).as(sistema.getSimpleName())
                    .doesNotContain(Carencia.class, Pedido.CarenciaPedido.class, PagamentosExtras.class, Pedido.PagamentoExtraPedido.class,
                            MotorCronograma.Entrada.class, Pedido.class);
            assertThat(Stream.of(sistema.getRecordComponents() == null ? new RecordComponent[0] : sistema.getRecordComponents()))
                    .isEmpty();
        }
    }
}
