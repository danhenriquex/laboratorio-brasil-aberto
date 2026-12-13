package io.github.danhenriquex.brasilaberto.simulador.dominio;

import static org.assertj.core.api.Assertions.assertThat;

import io.github.danhenriquex.brasilaberto.simulador.apoio.CasosReferencia;
import io.github.danhenriquex.brasilaberto.simulador.apoio.Simulacoes;
import io.github.danhenriquex.brasilaberto.simulador.api.Apresentacao;
import java.math.BigDecimal;
import java.util.List;
import java.util.Locale;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Amortizações extraordinárias (US6, T049; FR-026 a FR-028). Os casos de CR/ rodam no MotorCronogramaTest. */
class PagamentosExtrasTest {

    static final JsonMapper JSON = JsonMapper.builder().build();

    static String corpo(String sistema, String extras) {
        return """
                {"valor": "50000.00", "prazo_meses": 60, "sistema": "%s", "data_contratacao": "2026-02-15",
                 "taxa": {"forma": "informada", "valor": "1.2", "periodo": "mensal"}%s}""".formatted(sistema, extras);
    }

    static JsonNode simular(String sistema, String extras) {
        return Simulacoes.dados(JSON.readTree(corpo(sistema, extras)));
    }

    static String um(int mes, String valor, String efeito) {
        return ", \"pagamentos_extras\": [{\"mes\": %d, \"valor\": \"%s\", \"efeito\": \"%s\"}]".formatted(mes, valor, efeito);
    }

    static BigDecimal d(JsonNode no) {
        return new BigDecimal(no.asString());
    }

    @Test
    void haTresCasosDeExtrasPorSistemaComOsCasosPedidos() {
        for (String sistema : List.of("price-", "sac-")) {
            var casos = CasosReferencia.todos().stream()
                    .filter(c -> c.nome().startsWith(sistema) && c.pedido().has("pagamentos_extras")).toList();
            assertThat(casos).as(sistema).hasSizeGreaterThanOrEqualTo(3);
            assertThat(casos).as("um com vários extras e os dois efeitos").anyMatch(c -> {
                var efeitos = new java.util.HashSet<String>();
                c.pedido().get("pagamentos_extras").forEach(e -> efeitos.add(e.get("efeito").asString()));
                return efeitos.size() == 2;
            });
            assertThat(casos).as("um que quita").anyMatch(c -> c.esperado().get("prazo_final_meses").asInt()
                    < c.pedido().get("prazo_meses").asInt() / 2);
            assertThat(casos).as("um com IOF, carência e seguro")
                    .anyMatch(c -> c.pedido().has("iof") && c.pedido().has("carencia") && c.pedido().has("seguro"));
        }
    }

    @ParameterizedTest
    @ValueSource(strings = {"price", "sac"})
    void cenario1ReduzirPrazo(String sistema) {
        JsonNode sem = simular(sistema, "");
        JsonNode com = simular(sistema, um(12, "10000.00", "reduzir_prazo"));
        JsonNode p12 = com.get("parcelas").get(11);
        assertThat(d(p12.get("pagamento_extra"))).isEqualByComparingTo("10000.00");
        assertThat(d(p12.get("saldo"))).isEqualByComparingTo(d(sem.get("parcelas").get(11).get("saldo")).subtract(new BigDecimal("10000.00")));
        assertThat(com.get("prazo_final_meses").asInt()).isLessThan(60);
        // O valor de referência não muda: a prestação (Price) ou a amortização (SAC) da 13ª é a da 1ª.
        String campo = sistema.equals("price") ? "valor" : "amortizacao";
        assertThat(com.get("parcelas").get(12).get(campo)).isEqualTo(com.get("parcelas").get(0).get(campo));
    }

    @ParameterizedTest
    @ValueSource(strings = {"price", "sac"})
    void cenario2ReduzirParcela(String sistema) {
        JsonNode com = simular(sistema, um(12, "10000.00", "reduzir_parcela"));
        assertThat(com.get("prazo_final_meses").asInt()).isEqualTo(60);
        assertThat(com.get("parcelas")).hasSize(60);
        String campo = sistema.equals("price") ? "valor" : "amortizacao";
        assertThat(d(com.get("parcelas").get(12).get(campo))).isLessThan(d(com.get("parcelas").get(0).get(campo)));
        assertThat(com.get("parcelas").get(59).get("saldo").asString()).isEqualTo("0.00");
    }

    @ParameterizedTest
    @ValueSource(strings = {"reduzir_prazo", "reduzir_parcela"})
    void cenario3ExtraMaiorQueOSaldoQuita(String efeito) {
        JsonNode com = simular("price", um(10, "999999.00", efeito));
        JsonNode parcelas = com.get("parcelas");
        assertThat(parcelas).hasSize(10);
        assertThat(com.get("prazo_final_meses").asInt()).isEqualTo(10);
        JsonNode ultima = parcelas.get(9);
        assertThat(ultima.get("saldo").asString()).isEqualTo("0.00");
        JsonNode sem = simular("price", "");
        assertThat(ultima.get("pagamento_extra")).isEqualTo(sem.get("parcelas").get(9).get("saldo"));
        assertThat(com.get("totais").get("pagamentos_extras")).isEqualTo(ultima.get("pagamento_extra"));
    }

    @ParameterizedTest
    @ValueSource(strings = {"price", "sac"})
    void cenario5EconomiaDeJuros(String sistema) {
        JsonNode sem = simular(sistema, "");
        JsonNode com = simular(sistema, um(12, "10000.00", "reduzir_prazo"));
        assertThat(d(com.get("economia_juros")))
                .isEqualByComparingTo(d(sem.get("totais").get("juros")).subtract(d(com.get("totais").get("juros"))))
                .isPositive();
        assertThat(sem.get("economia_juros").isNull()).isTrue();
        // Nenhuma frase de recomendação nas premissas nem no aviso (Constituição VIII).
        var resultado = Simulacoes.SIMULADOR.simular(Simulacoes.pedido(JSON.readTree(corpo(sistema, um(12, "10000.00", "reduzir_prazo")))), "t");
        String textos = String.join(" ", resultado.meta().premissas().stream().map(Premissas.Premissa::texto).toList())
                .toLowerCase(Locale.ROOT);
        assertThat(textos).doesNotContain("recomend", "vale a pena", "compensa", "aconselh", "você deve");
        assertThat(resultado.meta().premissas()).extracting(Premissas.Premissa::id).contains("pagamentos-extras");
    }

    @Test
    void cenario6IofDoCronogramaOriginalECetDoFluxoEfetivo() {
        String iof = ", \"iof\": {\"forma_pagamento\": \"a_vista\"}";
        JsonNode sem = simular("price", iof);
        JsonNode com = simular("price", iof + um(12, "10000.00", "reduzir_prazo").replaceFirst("^, ", ", "));
        assertThat(com.get("iof").get("total")).isEqualTo(sem.get("iof").get("total"));
        assertThat(com.get("cet")).isNotEqualTo(sem.get("cet"));
        var resultado = Simulacoes.SIMULADOR.simular(Simulacoes.pedido(JSON.readTree(corpo("price", iof + um(12, "10000.00", "reduzir_prazo")))), "t");
        assertThat(resultado.meta().premissas()).extracting(Premissas.Premissa::id).contains("iof-pagamentos-extras");
        assertThat(Apresentacao.simulacao(resultado.simulacao()).get("economia_juros")).isNotNull();
    }
}
