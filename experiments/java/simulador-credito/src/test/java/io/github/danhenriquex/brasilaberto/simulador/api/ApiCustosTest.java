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

/** IOF, seguro, tarifas e CET pela API, e GET /v1/iof/aliquotas (US3, T031). */
class ApiCustosTest extends BaseApiTest {

    static final String BASE = """
            {"valor": "20000.00", "prazo_meses": 24, "sistema": "price", "data_contratacao": "2026-03-10",
             "taxa": {"forma": "informada", "valor": "1.5", "periodo": "mensal"}%s}""";

    MvcResult simular(String extra) throws Exception {
        return mvc.perform(post("/v1/simulacoes").contentType(MediaType.APPLICATION_JSON).content(BASE.formatted(extra))).andReturn();
    }

    JsonNode simularOk(String extra) throws Exception {
        JsonNode resposta = Apoio.assertSucesso(simular(extra), "RespostaSimulacao");
        Invariantes.verificar(resposta.get("dados"));
        return resposta;
    }

    static BigDecimal d(JsonNode no) {
        return new BigDecimal(no.asString());
    }

    @Test
    void iofDePessoaFisica() throws Exception {
        JsonNode resposta = simularOk(", \"iof\": {\"forma_pagamento\": \"a_vista\"}");
        JsonNode iof = resposta.get("dados").get("iof");
        assertThat(iof.get("aliquota_diaria").asString()).isEqualTo("0.008200");
        assertThat(iof.get("aliquota_adicional").asString()).isEqualTo("0.380000");
        assertThat(d(iof.get("total"))).isEqualByComparingTo(d(iof.get("diario")).add(d(iof.get("adicional"))));
        assertThat(iof.get("norma").asString()).contains("Decreto nº 6.306/2007");
        assertThat(iof.get("vigencia").get("inicio").asString()).isEqualTo("2022-01-01");
        assertThat(iof.get("vigencia").get("fim").isNull()).isTrue();
        assertThat(ApiSimulacaoTest.ids(resposta)).contains("iof-calculo");
    }

    @Test
    void iofIncorporadoContraAVista() throws Exception {
        JsonNode incorporado = simularOk(", \"iof\": {\"forma_pagamento\": \"incorporado\"}").get("dados");
        assertThat(d(incorporado.get("valor_liberado"))).isEqualByComparingTo("20000.00");
        assertThat(d(incorporado.get("valor_financiado"))).isEqualByComparingTo(new BigDecimal("20000.00").add(d(incorporado.get("iof").get("total"))));
        JsonNode aVista = simularOk(", \"iof\": {\"forma_pagamento\": \"a_vista\"}").get("dados");
        assertThat(d(aVista.get("valor_financiado"))).isEqualByComparingTo("20000.00");
        assertThat(d(aVista.get("valor_liberado"))).isEqualByComparingTo(new BigDecimal("20000.00").subtract(d(aVista.get("iof").get("total"))));
    }

    @Test
    void seguroSeparadoEmCadaParcela() throws Exception {
        JsonNode fixo = simularOk(", \"seguro\": {\"tipo\": \"fixo\", \"valor\": \"12.50\"}").get("dados");
        fixo.get("parcelas").forEach(p -> assertThat(p.get("seguro").asString()).isEqualTo("12.50"));
        assertThat(d(fixo.get("totais").get("seguro"))).isEqualByComparingTo("300.00");
        JsonNode percentual = simularOk(", \"seguro\": {\"tipo\": \"percentual_saldo\", \"valor\": \"0.05\"}").get("dados");
        // 0,05% de 20000.00 antes da primeira parcela
        assertThat(percentual.get("parcelas").get(0).get("seguro").asString()).isEqualTo("10.00");
        List<BigDecimal> seguros = new ArrayList<>();
        percentual.get("parcelas").forEach(p -> seguros.add(d(p.get("seguro"))));
        assertThat(seguros).isSortedAccordingTo((a, b) -> b.compareTo(a));
    }

    @Test
    void tarifasComNomeEFormaEntramNoCet() throws Exception {
        JsonNode semTarifas = simularOk("").get("dados");
        JsonNode dados = simularOk(", \"tarifas\": [{\"nome\": \"Tarifa de cadastro\", \"valor\": \"350.00\", \"forma_pagamento\": \"a_vista\"},"
                + " {\"nome\": \"Registro\", \"valor\": \"120.00\", \"forma_pagamento\": \"incorporada\"}]").get("dados");
        assertThat(dados.get("tarifas")).hasSize(2);
        assertThat(dados.get("tarifas").get(0).get("nome").asString()).isEqualTo("Tarifa de cadastro");
        assertThat(dados.get("tarifas").get(1).get("forma_pagamento").asString()).isEqualTo("incorporada");
        assertThat(d(dados.get("valor_financiado"))).isEqualByComparingTo("20120.00");
        assertThat(d(dados.get("valor_liberado"))).isEqualByComparingTo("19650.00");
        assertThat(d(dados.get("totais").get("tarifas"))).isEqualByComparingTo("470.00");
        assertThat(d(dados.get("cet").get("anual"))).isGreaterThan(d(semTarifas.get("cet").get("anual")));
    }

    @Test
    void cetComNormaEMensalDerivado() throws Exception {
        JsonNode resposta = simularOk("");
        JsonNode cet = resposta.get("dados").get("cet");
        assertThat(cet.get("norma").asString()).isEqualTo("Resolução CMN nº 4.881/2020, art. 4º");
        assertThat(cet.get("anual").asString()).matches("\\d+\\.\\d{2}");
        assertThat(cet.get("mensal_equivalente").asString()).matches("\\d+\\.\\d{6}");
        assertThat(cet.get("motivo").isNull()).isTrue();
        assertThat(ApiSimulacaoTest.ids(resposta)).contains("cet-norma", "cet-mensal-derivado");
    }

    @Test
    void pessoaJuridicaTemPremissasProprias() throws Exception {
        JsonNode resposta = simularOk(", \"tomador\": \"pessoa_juridica\", \"iof\": {\"forma_pagamento\": \"a_vista\"}");
        assertThat(ApiSimulacaoTest.ids(resposta)).contains("cet-tomador", "iof-pessoa-juridica");
    }

    @Test
    void periodosRecusadosComMotivo() throws Exception {
        String pj2025 = """
                {"valor": "20000.00", "prazo_meses": 24, "sistema": "price", "data_contratacao": "2025-06-15",
                 "tomador": "pessoa_juridica", "iof": {"forma_pagamento": "a_vista"},
                 "taxa": {"forma": "informada", "valor": "1.5", "periodo": "mensal"}}""";
        JsonNode corpo = Apoio.assertProblema(mvc.perform(post("/v1/simulacoes").contentType(MediaType.APPLICATION_JSON).content(pj2025)).andReturn(),
                400, "entrada-invalida");
        assertThat(corpo.get("erros").get(0).get("mensagem").asString()).contains("não é oferecido");
        String pf2021 = pj2025.replace("2025-06-15", "2021-06-01").replace("pessoa_juridica", "pessoa_fisica");
        corpo = Apoio.assertProblema(mvc.perform(post("/v1/simulacoes").contentType(MediaType.APPLICATION_JSON).content(pf2021)).andReturn(),
                400, "entrada-invalida");
        assertThat(corpo.get("erros").get(0).get("mensagem").asString()).contains("2022-01-01");
    }

    @Test
    void iofAVistaQueConsomeOCreditoERecusado() throws Exception {
        // tarifas à vista de 99.99 sobre 100.00: o IOF à vista deixa o valor liberado negativo
        String corpo = """
                {"valor": "100.00", "prazo_meses": 12, "sistema": "price", "data_contratacao": "2026-03-10",
                 "iof": {"forma_pagamento": "a_vista"},
                 "tarifas": [{"nome": "x", "valor": "99.99", "forma_pagamento": "a_vista"}],
                 "taxa": {"forma": "informada", "valor": "1", "periodo": "mensal"}}""";
        JsonNode problema = Apoio.assertProblema(mvc.perform(post("/v1/simulacoes").contentType(MediaType.APPLICATION_JSON).content(corpo)).andReturn(),
                400, "entrada-invalida");
        assertThat(problema.get("erros").get(0).get("mensagem").asString()).contains("valor liberado");
    }

    @Test
    void aliquotasDeIof() throws Exception {
        JsonNode corpo = Apoio.assertSucesso(mvc.perform(get("/v1/iof/aliquotas")).andReturn(), "RespostaAliquotas");
        assertThat(corpo.get("dados")).hasSize(4);
        JsonNode naoOferecido = corpo.get("dados").get(2);
        assertThat(naoOferecido.get("oferecido").asBoolean()).isFalse();
        assertThat(naoOferecido.get("diaria").isNull()).isTrue();
        assertThat(naoOferecido.get("teto_dias").isNull()).isTrue();
        assertThat(naoOferecido.get("motivo").asString()).contains("ADC 96");
        assertThat(corpo.get("dados").get(0).get("diaria").asString()).isEqualTo("0.008200");
        assertThat(corpo.get("dados").get(0).get("teto_dias").asInt()).isEqualTo(365);
        assertThat(corpo.get("meta").get("verificado_em").asString()).isEqualTo("2026-12-13");
        assertThat(corpo.get("meta").get("fontes").get(0).asString()).contains("planalto.gov.br");
        assertThat(E2.pedidosTotais()).isZero();
    }
}
