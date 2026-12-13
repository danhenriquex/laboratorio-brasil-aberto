package io.github.danhenriquex.brasilaberto.simulador.api;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

import io.github.danhenriquex.brasilaberto.simulador.apoio.Invariantes;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MvcResult;
import tools.jackson.databind.JsonNode;

/** POST /v1/simulacoes com taxa informada (US1, T020). */
class ApiSimulacaoTest extends BaseApiTest {

    static final String PRICE_CALCULADORA = """
            {"valor": "1290.00", "prazo_meses": 4, "sistema": "%s", "data_contratacao": "2026-01-15",
             "taxa": {"forma": "informada", "valor": "1.99", "periodo": "mensal"}}""";

    MvcResult simular(String corpo) throws Exception {
        return mvc.perform(post("/v1/simulacoes").contentType(MediaType.APPLICATION_JSON).content(corpo)).andReturn();
    }

    JsonNode simularOk(String corpo) throws Exception {
        JsonNode resposta = Apoio.assertSucesso(simular(corpo), "RespostaSimulacao");
        Invariantes.verificar(resposta.get("dados"));
        return resposta;
    }

    @Test
    void priceDaCalculadoraDoCidadao() throws Exception {
        JsonNode dados = simularOk(PRICE_CALCULADORA.formatted("price")).get("dados");
        assertThat(dados.get("parcelas")).hasSize(4);
        assertThat(dados.get("parcelas").get(0).get("valor").asString()).isEqualTo("338.70");
        assertThat(dados.get("parcelas").get(3).get("saldo").asString()).isEqualTo("0.00");
        assertThat(dados.get("parcelas").get(0).get("vencimento").asString()).isEqualTo("2026-02-15");
        assertThat(dados.get("sistema").asString()).isEqualTo("price");
        assertThat(dados.get("iof").isNull()).isTrue();
        assertThat(dados.get("economia_juros").isNull()).isTrue();
    }

    @Test
    void sacComParcelasDecrescentes() throws Exception {
        JsonNode parcelas = simularOk(PRICE_CALCULADORA.formatted("sac")).get("dados").get("parcelas");
        assertThat(parcelas.get(0).get("amortizacao").asString()).isEqualTo("322.50");
        List<BigDecimal> valores = new ArrayList<>();
        parcelas.forEach(p -> valores.add(new BigDecimal(p.get("valor").asString())));
        assertThat(valores).isSortedAccordingTo((a, b) -> b.compareTo(a));
    }

    @Test
    void taxaAnualConvertida() throws Exception {
        JsonNode resposta = simularOk("""
                {"valor": "50000", "prazo_meses": 48, "sistema": "price",
                 "taxa": {"forma": "informada", "valor": 12, "periodo": "anual"}}""");
        assertThat(resposta.get("dados").get("taxa").get("mensal").asString()).isEqualTo("0.948879");
        assertThat(ids(resposta)).contains("conversao-taxa");
    }

    @Test
    void taxaZeroSemJuros() throws Exception {
        JsonNode dados = simularOk("""
                {"valor": "100000.00", "prazo_meses": 12, "sistema": "price",
                 "taxa": {"forma": "informada", "valor": "0", "periodo": "mensal"}}""").get("dados");
        assertThat(dados.get("totais").get("juros").asString()).isEqualTo("0.00");
        assertThat(dados.get("parcelas").get(11).get("valor").asString()).isEqualTo("8333.37");
        assertThat(dados.get("cet").get("anual").asString()).isEqualTo("0.00");
    }

    @Test
    void entradaInvalidaListaTodosOsCampos() throws Exception {
        JsonNode corpo = Apoio.assertProblema(simular("{\"valor\": \"-1\", \"prazo_meses\": 0, \"sistema\": \"xyz\", \"taxa\": {}}"),
                400, "entrada-invalida");
        assertThat(corpo.get("erros")).hasSize(4);
        List<String> campos = new ArrayList<>();
        corpo.get("erros").forEach(e -> campos.add(e.get("campo").asString()));
        assertThat(campos).containsExactly("valor", "prazo_meses", "sistema", "taxa");
    }

    @Test
    void corpoVazioOuNaoJson() throws Exception {
        Apoio.assertProblema(mvc.perform(post("/v1/simulacoes").contentType(MediaType.APPLICATION_JSON)).andReturn(), 400, "entrada-invalida");
        Apoio.assertProblema(simular("nada"), 400, "entrada-invalida");
        Apoio.assertProblema(mvc.perform(post("/v1/simulacoes").contentType(MediaType.TEXT_PLAIN)
                .content(PRICE_CALCULADORA.formatted("price"))).andReturn(), 400, "entrada-invalida");
    }

    @Test
    void getNaRotaDeCalculoE404() throws Exception {
        Apoio.assertProblema(mvc.perform(get("/v1/simulacoes")).andReturn(), 404, "nao-encontrado");
    }

    @Test
    void metaComProcedenciaDoCalculo() throws Exception {
        JsonNode meta = simularOk(PRICE_CALCULADORA.formatted("price")).get("meta");
        assertThat(meta.get("calculado_em").asString()).isEqualTo("2026-12-13T15:00:00.123Z");
        assertThat(meta.get("versao_regras").asString()).isEqualTo("2026-12-13");
        assertThat(meta.get("aviso").asString()).contains("simulação");
        assertThat(meta.get("taxa_referencia").isNull()).isTrue();
        assertThat(ids(simularOk(PRICE_CALCULADORA.formatted("price"))))
                .contains("arredondamento", "conversao-taxa", "vencimento", "juros-mensais", "cet-norma");
    }

    @Test
    void dadosNaoRecomendamNada() throws Exception {
        String dados = simularOk(PRICE_CALCULADORA.formatted("price")).get("dados").toString().toLowerCase();
        assertThat(dados).doesNotContain("recomend", "melhor", "vantajos");
    }

    @Test
    void prazoEncurtadoPeloArredondamentoTemPremissa() throws Exception {
        JsonNode resposta = simularOk("""
                {"valor": "100.00", "prazo_meses": 600, "sistema": "sac",
                 "taxa": {"forma": "informada", "valor": "0", "periodo": "mensal"}}""");
        assertThat(resposta.get("dados").get("prazo_final_meses").asInt()).isEqualTo(589);
        assertThat(ids(resposta)).contains("prazo-encurtado");
    }

    static List<String> ids(JsonNode resposta) {
        List<String> ids = new ArrayList<>();
        resposta.get("meta").get("premissas").forEach(p -> ids.add(p.get("id").asString()));
        return ids;
    }
}
