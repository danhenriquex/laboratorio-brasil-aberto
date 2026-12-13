package io.github.danhenriquex.brasilaberto.simulador.dominio;

import static org.assertj.core.api.Assertions.assertThat;

import io.github.danhenriquex.brasilaberto.simulador.apoio.CasosReferencia;
import io.github.danhenriquex.brasilaberto.simulador.apoio.CasosReferencia.Caso;
import io.github.danhenriquex.brasilaberto.simulador.apoio.Contrato;
import io.github.danhenriquex.brasilaberto.simulador.apoio.Invariantes;
import io.github.danhenriquex.brasilaberto.simulador.apoio.Simulacoes;
import java.math.BigDecimal;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;
import tools.jackson.databind.JsonNode;

/**
 * Cada caso de referência do gerador independente em Python (SC-001, SC-003, SC-005) dá exatamente a mesma
 * tabela, linha a linha e centavo a centavo, e os mesmos totais (T018).
 */
class MotorCronogramaTest {

    static Stream<Caso> casos() {
        return CasosReferencia.todos().stream();
    }

    @Test
    void haDezCasosSemCustosPorSistema() {
        List<Caso> todos = CasosReferencia.todos();
        assertThat(todos.stream().filter(c -> c.nome().startsWith("price-") && semCustos(c))).hasSizeGreaterThanOrEqualTo(10);
        assertThat(todos.stream().filter(c -> c.nome().startsWith("sac-") && semCustos(c))).hasSizeGreaterThanOrEqualTo(10);
    }

    private static boolean semCustos(Caso c) {
        return Stream.of("iof", "seguro", "tarifas", "carencia", "pagamentos_extras").noneMatch(c.pedido()::has);
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("casos")
    void igualAoCasoDeReferencia(Caso caso) {
        JsonNode dados = Simulacoes.dados(caso.pedido());
        JsonNode esperado = caso.esperado();
        Contrato.validar("Simulacao", dados);
        Invariantes.verificar(dados);

        assertThat(dados.get("taxa").get("mensal").asString()).as("taxa mensal").isEqualTo(esperado.get("taxa_mensal").asString());
        assertThat(dados.get("taxa").get("anual").asString()).as("taxa anual").isEqualTo(esperado.get("taxa_anual").asString());
        for (String campo : List.of("valor_financiado", "valor_liberado", "prazo_final_meses")) {
            assertThat(dados.get(campo)).as(campo).isEqualTo(esperado.get(campo));
        }
        JsonNode parcelas = dados.get("parcelas");
        JsonNode esperadas = esperado.get("parcelas");
        for (int k = 0; k < Math.min(parcelas.size(), esperadas.size()); k++) {
            assertThat(parcelas.get(k)).as("parcela %d de %s", k + 1, caso.nome()).isEqualTo(esperadas.get(k));
        }
        assertThat(parcelas.size()).as("número de parcelas").isEqualTo(esperadas.size());
        assertThat(dados.get("totais")).as("totais").isEqualTo(esperado.get("totais"));
        for (String campo : List.of("iof", "cet", "economia_juros")) {
            if (!esperado.has(campo)) {
                continue;
            }
            JsonNode valor = esperado.get(campo);
            if (valor.isObject()) {
                // só os campos que o gerador calcula (o "cet" esperado não traz motivo nem norma)
                for (String nome : valor.propertyNames()) {
                    assertThat(dados.get(campo).get(nome)).as(campo + "." + nome).isEqualTo(valor.get(nome));
                }
            } else {
                assertThat(dados.get(campo)).as(campo).isEqualTo(valor);
            }
        }
    }

    /** FR-004: num trecho só, a prestação (Price) ou a amortização (SAC) é igual em todas as parcelas, menos a última. */
    @ParameterizedTest(name = "{0}")
    @MethodSource("casos")
    void valorDeReferenciaConstante(Caso caso) {
        if (!semCustos(caso)) {
            return;
        }
        JsonNode parcelas = Simulacoes.dados(caso.pedido()).get("parcelas");
        Set<BigDecimal> valores = new HashSet<>();
        for (int k = 0; k < parcelas.size() - 1; k++) {
            JsonNode p = parcelas.get(k);
            valores.add(new BigDecimal(p.get(caso.nome().startsWith("price-") ? "valor" : "amortizacao").asString()));
        }
        assertThat(valores).as(caso.nome()).hasSizeLessThanOrEqualTo(1);
    }

    @Test
    void taxaAnualConvertidaParaMensal() {
        JsonNode dados = Simulacoes.dados(CasosReferencia.caso("price-50000-48m-12aa").pedido());
        assertThat(dados.get("taxa").get("mensal").asString()).isEqualTo("0.948879");
        assertThat(dados.get("taxa").get("anual").asString()).isEqualTo("12.000000");
        assertThat(dados.get("taxa").get("forma").asString()).isEqualTo("informada");
    }

    @Test
    void sacEPriceNaoConhecemAsOutrasRegras() {
        for (Class<?> sistema : List.of(Sac.class, Price.class)) {
            Stream.concat(Stream.of(sistema.getDeclaredFields()).map(f -> f.getType()),
                            Stream.of(sistema.getDeclaredMethods()).flatMap(m -> Stream.of(m.getParameterTypes())))
                    .forEach(tipo -> assertThat(tipo).as(sistema.getSimpleName())
                            .isNotIn(Carencia.class, PagamentosExtras.class, Seguro.class, Pedido.class, Cronograma.class));
        }
    }
}
