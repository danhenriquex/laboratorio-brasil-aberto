package io.github.danhenriquex.brasilaberto.simulador.apoio;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** O validador do contrato funciona: aceita o que o contrato aceita e recusa o resto (T007). */
class ContratoTest {

    private static final JsonMapper JSON = JsonMapper.builder().build();

    private static JsonNode json(String texto) {
        return JSON.readTree(texto);
    }

    @Test
    void respostaSemMetaERecusada() {
        assertThat(Contrato.erros("RespostaSimulacao", json("{\"dados\": {}}"))).isNotEmpty();
    }

    @Test
    void pedidoComCampoAMaisERecusado() {
        String pedido = """
                {"valor": "1000.00", "prazo_meses": 12, "sistema": "price",
                 "taxa": {"forma": "informada", "valor": "1", "periodo": "mensal"}%s}""";
        assertThat(Contrato.erros("PedidoSimulacao", json(pedido.formatted("")))).isEmpty();
        assertThat(Contrato.erros("PedidoSimulacao", json(pedido.formatted(", \"cpf\": \"12345678900\"")))).isNotEmpty();
    }

    @Test
    void dinheiroComDuasCasas() {
        assertThat(Contrato.erros("Dinheiro", json("\"1.50\""))).isEmpty();
        assertThat(Contrato.erros("Dinheiro", json("\"1.5\""))).isNotEmpty();
    }

    @Test
    void problemaComTipoConhecido() {
        String problema = """
                {"type": "urn:brasil-aberto:problema:%s", "title": "t", "status": 400, "detail": "d", "correlacao_id": "abc"}""";
        assertThat(Contrato.erros("Problema", json(problema.formatted("entrada-invalida")))).isEmpty();
        assertThat(Contrato.erros("Problema", json(problema.formatted("inventado")))).isNotEmpty();
    }
}
