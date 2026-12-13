package io.github.danhenriquex.brasilaberto.simulador.api;

import static org.assertj.core.api.Assertions.assertThat;

import io.github.danhenriquex.brasilaberto.simulador.apoio.Contrato;
import java.io.IOException;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import org.springframework.test.web.servlet.MvcResult;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Asserções comuns dos testes de API. */
final class Apoio {

    static final JsonMapper JSON = JsonMapper.builder().build();

    private Apoio() {}

    static JsonNode json(MvcResult r) throws Exception {
        return JSON.readTree(r.getResponse().getContentAsString(StandardCharsets.UTF_8));
    }

    /** Problem+json conforme o contrato, com a correlação do cabeçalho. */
    static JsonNode assertProblema(MvcResult r, int status, String tipo) throws Exception {
        assertThat(r.getResponse().getStatus()).as(r.getResponse().getContentAsString()).isEqualTo(status);
        assertThat(r.getResponse().getContentType()).startsWith("application/problem+json");
        JsonNode corpo = json(r);
        assertThat(corpo.get("type").asString()).isEqualTo("urn:brasil-aberto:problema:" + tipo);
        assertThat(corpo.get("status").asInt()).isEqualTo(status);
        assertThat(corpo.get("detail").asString()).isNotBlank();
        assertThat(corpo.get("correlacao_id").asString()).isEqualTo(r.getResponse().getHeader("X-Correlation-Id"));
        Contrato.validar(tipo.equals("entrada-invalida") ? "ProblemaEntrada" : "Problema", corpo);
        return corpo;
    }

    /** Resposta 200 em JSON, validada contra o schema do contrato. */
    static JsonNode assertSucesso(MvcResult r, String schema) throws Exception {
        assertThat(r.getResponse().getStatus()).as(r.getResponse().getContentAsString()).isEqualTo(200);
        assertThat(r.getResponse().getContentType()).startsWith("application/json");
        JsonNode corpo = json(r);
        Contrato.validar(schema, corpo);
        return corpo;
    }

    record RespostaCrua(int status, Map<String, String> cabecalhos, String corpo, String bruto) {
        String cabecalho(String nome) {
            return cabecalhos.get(nome.toLowerCase(Locale.ROOT));
        }
    }

    /** Pedido HTTP escrito à mão no socket, contra o Tomcat de verdade (como no E4). */
    static RespostaCrua pedidoCru(int porta, String metodo, String alvo, String... cabecalhosExtras) throws IOException {
        try (Socket socket = new Socket("127.0.0.1", porta)) {
            socket.setSoTimeout(10_000);
            var pedido = new StringBuilder(metodo + " " + alvo + " HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n");
            for (String cabecalho : cabecalhosExtras) {
                pedido.append(cabecalho).append("\r\n");
            }
            socket.getOutputStream().write(pedido.append("\r\n").toString().getBytes(StandardCharsets.US_ASCII));
            String bruto = new String(socket.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
            int fim = bruto.indexOf("\r\n\r\n");
            String[] linhas = bruto.substring(0, fim).split("\r\n");
            Map<String, String> cabecalhos = new HashMap<>();
            for (int i = 1; i < linhas.length; i++) {
                int doisPontos = linhas[i].indexOf(':');
                cabecalhos.put(linhas[i].substring(0, doisPontos).trim().toLowerCase(Locale.ROOT), linhas[i].substring(doisPontos + 1).trim());
            }
            return new RespostaCrua(Integer.parseInt(linhas[0].split(" ")[1]), cabecalhos, bruto.substring(fim + 4), bruto);
        }
    }
}
