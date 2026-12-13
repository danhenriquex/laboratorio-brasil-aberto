package io.github.danhenriquex.brasilaberto.simulador.apoio;

import static com.github.tomakehurst.wiremock.client.WireMock.aResponse;
import static com.github.tomakehurst.wiremock.client.WireMock.get;
import static com.github.tomakehurst.wiremock.client.WireMock.getRequestedFor;
import static com.github.tomakehurst.wiremock.client.WireMock.urlPathEqualTo;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;

import com.github.tomakehurst.wiremock.WireMockServer;
import com.github.tomakehurst.wiremock.client.ResponseDefinitionBuilder;
import com.github.tomakehurst.wiremock.verification.LoggedRequest;
import java.util.List;

/** O serviço de séries (E2) simulado com WireMock em 127.0.0.1, porta aleatória (como o respx nos serviços Python). */
public final class SeriesSimulado {

    private final WireMockServer servidor;

    public SeriesSimulado() {
        servidor = new WireMockServer(options().dynamicPort().bindAddress("127.0.0.1"));
        servidor.start();
    }

    public String url() {
        return "http://127.0.0.1:" + servidor.port();
    }

    public WireMockServer servidor() {
        return servidor;
    }

    public void limpar() {
        servidor.resetAll();
    }

    public void responder(String caminho, ResponseDefinitionBuilder resposta) {
        servidor.stubFor(get(urlPathEqualTo(caminho)).willReturn(resposta));
    }

    public void responderJson(String caminho, int status, String corpo) {
        String tipo = status >= 400 ? "application/problem+json" : "application/json";
        responder(caminho, aResponse().withStatus(status).withHeader("Content-Type", tipo).withBody(corpo));
    }

    /** Uma resposta do E2 guardada em src/test/resources/e2/. */
    public void responderArquivo(String caminho, int status, String arquivo) {
        responderJson(caminho, status, Repositorio.recurso("e2/" + arquivo));
    }

    public List<LoggedRequest> pedidos(String caminho) {
        return servidor.findAll(getRequestedFor(urlPathEqualTo(caminho)));
    }

    public int pedidosTotais() {
        return servidor.getAllServeEvents().size();
    }
}
