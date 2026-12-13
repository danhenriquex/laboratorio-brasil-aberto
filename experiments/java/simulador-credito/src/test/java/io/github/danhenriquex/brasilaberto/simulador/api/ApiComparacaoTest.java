package io.github.danhenriquex.brasilaberto.simulador.api;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

import io.github.danhenriquex.brasilaberto.simulador.apoio.CasosReferencia;
import io.github.danhenriquex.brasilaberto.simulador.apoio.CasosReferencia.Caso;
import java.math.BigDecimal;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;
import org.springframework.http.MediaType;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.ObjectNode;

/** POST /v1/simulacoes/comparacao (US2, T025): cada lado é a simulação isolada; diferenças price − sac. */
class ApiComparacaoTest extends BaseApiTest {

    static Stream<Caso> casos() {
        return CasosReferencia.todos().stream().filter(c -> c.nome().startsWith("price-")).limit(5);
    }

    JsonNode enviar(String rota, JsonNode corpo) throws Exception {
        return Apoio.json(mvc.perform(post(rota).contentType(MediaType.APPLICATION_JSON).content(corpo.toString())).andReturn());
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("casos")
    void cadaLadoEIgualASimulacaoIsolada(Caso caso) throws Exception {
        ObjectNode semSistema = (ObjectNode) caso.pedido().deepCopy();
        semSistema.remove("sistema");
        var r = mvc.perform(post("/v1/simulacoes/comparacao").contentType(MediaType.APPLICATION_JSON).content(semSistema.toString())).andReturn();
        JsonNode dados = Apoio.assertSucesso(r, "RespostaComparacao").get("dados");

        for (String sistema : new String[] {"sac", "price"}) {
            ObjectNode comSistema = (ObjectNode) semSistema.deepCopy();
            comSistema.put("sistema", sistema);
            JsonNode isolada = enviar("/v1/simulacoes", comSistema).get("dados");
            JsonNode parcelas = isolada.get("parcelas");
            JsonNode resumo = dados.get(sistema);
            assertThat(resumo.get("primeira_parcela")).isEqualTo(parcelas.get(0).get("valor"));
            assertThat(resumo.get("ultima_parcela")).isEqualTo(parcelas.get(parcelas.size() - 1).get("valor"));
            BigDecimal maior = BigDecimal.ZERO;
            for (JsonNode p : parcelas) {
                maior = maior.max(new BigDecimal(p.get("valor").asString()));
            }
            assertThat(resumo.get("maior_parcela").asString()).isEqualTo(maior.toPlainString());
            assertThat(resumo.get("valor_pago")).isEqualTo(isolada.get("totais").get("valor_pago"));
            assertThat(resumo.get("juros")).isEqualTo(isolada.get("totais").get("juros"));
            assertThat(resumo.get("cet_anual")).isEqualTo(isolada.get("cet").get("anual"));
            assertThat(resumo.get("prazo_final_meses")).isEqualTo(isolada.get("prazo_final_meses"));
        }
        BigDecimal valorPago = new BigDecimal(dados.get("price").get("valor_pago").asString())
                .subtract(new BigDecimal(dados.get("sac").get("valor_pago").asString()));
        BigDecimal juros = new BigDecimal(dados.get("price").get("juros").asString())
                .subtract(new BigDecimal(dados.get("sac").get("juros").asString()));
        assertThat(dados.get("diferencas").get("valor_pago").asString()).isEqualTo(valorPago.toPlainString());
        assertThat(dados.get("diferencas").get("juros").asString()).isEqualTo(juros.toPlainString());
    }

    @Test
    void naoDizQualEMelhor() throws Exception {
        var r = mvc.perform(post("/v1/simulacoes/comparacao").contentType(MediaType.APPLICATION_JSON).content("""
                {"valor": "200000.00", "prazo_meses": 360, "taxa": {"forma": "informada", "valor": "0.9", "periodo": "mensal"}}""")).andReturn();
        JsonNode resposta = Apoio.assertSucesso(r, "RespostaComparacao");
        assertThat(resposta.get("dados").toString().toLowerCase()).doesNotContain("recomend", "melhor", "vantajos");
        // juros maiores no Price com a mesma taxa e o mesmo prazo
        assertThat(new BigDecimal(resposta.get("dados").get("diferencas").get("juros").asString())).isPositive();
    }

    @Test
    void sistemaNaoEAceitoNaComparacao() throws Exception {
        var r = mvc.perform(post("/v1/simulacoes/comparacao").contentType(MediaType.APPLICATION_JSON).content("""
                {"valor": "1000.00", "prazo_meses": 12, "sistema": "sac",
                 "taxa": {"forma": "informada", "valor": "1", "periodo": "mensal"}}""")).andReturn();
        JsonNode corpo = Apoio.assertProblema(r, 400, "entrada-invalida");
        assertThat(corpo.get("erros").get(0).get("campo").asString()).isEqualTo("sistema");
    }
}
