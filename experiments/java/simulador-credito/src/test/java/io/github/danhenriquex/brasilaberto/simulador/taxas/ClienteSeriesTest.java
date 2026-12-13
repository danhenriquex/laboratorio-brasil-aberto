package io.github.danhenriquex.brasilaberto.simulador.taxas;

import static com.github.tomakehurst.wiremock.client.WireMock.aResponse;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.github.danhenriquex.brasilaberto.simulador.apoio.Contrato;
import io.github.danhenriquex.brasilaberto.simulador.apoio.Repositorio;
import io.github.danhenriquex.brasilaberto.simulador.apoio.SeriesSimulado;
import io.github.danhenriquex.brasilaberto.simulador.erros.ErroDominio;
import io.github.danhenriquex.brasilaberto.simulador.erros.FonteIndisponivel;
import io.github.danhenriquex.brasilaberto.simulador.erros.FonteLenta;
import io.github.danhenriquex.brasilaberto.simulador.erros.RespostaInesperadaDaFonte;
import java.net.ServerSocket;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.ValueSource;
import tools.jackson.databind.json.JsonMapper;

/** O cliente do E2 contra o E2 simulado (T039, R7). */
class ClienteSeriesTest {

    static final SeriesSimulado E2 = new SeriesSimulado();
    static final String SELIC = "/v1/indicadores/atuais";
    static final String VEICULOS = "/v1/series/20749/observacoes";

    final ClienteSeries cliente = new ClienteSeries(E2.url(), Duration.ofMillis(300));

    @BeforeEach
    void limpar() {
        E2.limpar();
    }

    @AfterAll
    static void parar() {
        E2.servidor().stop();
    }

    @Test
    void respostasSimuladasSeguemOContratoDoE2() {
        var json = JsonMapper.builder().build();
        Contrato.E2.conferir("RespostaIndicadoresAtuais", json.readTree(Repositorio.recurso("e2/indicadores-atuais.json")));
        for (String arquivo : new String[] {"observacoes-20749.json", "observacoes-20772.json", "observacoes-desordenadas.json",
                "observacoes-vazia.json"}) {
            Contrato.E2.conferir("RespostaObservacoes", json.readTree(Repositorio.recurso("e2/" + arquivo)));
        }
        for (String arquivo : new String[] {"problema-502.json", "problema-504.json", "serie-fora-do-catalogo-404.json"}) {
            Contrato.E2.conferir("Problema", json.readTree(Repositorio.recurso("e2/" + arquivo)));
        }
    }

    @Test
    void leASelicComAProcedenciaDaSerie432() {
        E2.responderArquivo(SELIC, 200, "indicadores-atuais.json");
        var leitura = cliente.selic("corr-selic");

        assertThat(leitura.valor()).isEqualByComparingTo("15.0");
        assertThat(leitura.dataReferencia()).isEqualTo(LocalDate.of(2026, 12, 12));
        assertThat(leitura.nomeSerie()).isEqualTo("Taxa de juros - Meta Selic definida pelo Copom");
        var origem = leitura.origem();
        assertThat(origem.fonte()).isEqualTo("Banco Central do Brasil — SGS");
        assertThat(origem.urlFonte()).isEqualTo("https://api.bcb.gov.br/dados/serie/bcdata.sgs.432/dados/ultimos/1?formato=json");
        assertThat(origem.coletadoEm()).isEqualTo(Instant.parse("2026-12-13T14:45:00Z"));
        assertThat(origem.licenca()).isEqualTo("ODbL");
        assertThat(origem.desatualizado()).isFalse();
        assertThat(origem.urlConsultada()).isEqualTo(E2.url() + SELIC);

        var pedido = E2.pedidos(SELIC).getFirst();
        assertThat(pedido.getHeader("Accept")).isEqualTo("application/json");
        assertThat(pedido.getHeader("X-Correlation-Id")).isEqualTo("corr-selic");
    }

    @Test
    void usaAUltimaObservacao() {
        E2.responderArquivo(VEICULOS, 200, "observacoes-20749.json");
        var leitura = cliente.ultimaObservacao("20749", "corr-media");

        assertThat(leitura.valor()).isEqualByComparingTo("26.32");
        assertThat(leitura.dataReferencia()).isEqualTo(LocalDate.of(2026, 10, 1));
        assertThat(leitura.nomeSerie()).startsWith("Taxa média de juros das operações de crédito com recursos livres");
        assertThat(leitura.origem().urlDocumentacao()).contains("dadosabertos.bcb.gov.br/dataset/20749-");
        assertThat(leitura.origem().urlConsultada()).isEqualTo(E2.url() + VEICULOS);
        assertThat(E2.pedidos(VEICULOS).getFirst().getHeader("X-Correlation-Id")).isEqualTo("corr-media");
    }

    @Test
    void ordenaAsObservacoesAntesDePegarAUltima() {
        E2.responderArquivo(VEICULOS, 200, "observacoes-desordenadas.json");
        var leitura = cliente.ultimaObservacao("20749", "c");
        assertThat(leitura.valor()).isEqualByComparingTo("26.32");
        assertThat(leitura.dataReferencia()).isEqualTo(LocalDate.of(2026, 10, 1));
    }

    @Test
    void repeteODesatualizadoDoE2() {
        E2.responderArquivo("/v1/series/20772/observacoes", 200, "observacoes-20772.json");
        assertThat(cliente.ultimaObservacao("20772", "c").origem().desatualizado()).isTrue();
    }

    @Test
    void leONumeroPeloTextoSemPassarPorDouble() {
        String corpo = Repositorio.recurso("e2/observacoes-20749.json").replace("26.32", "26.320000000000000001");
        E2.responderJson(VEICULOS, 200, corpo);
        assertThat(cliente.ultimaObservacao("20749", "c").valor().toPlainString()).isEqualTo("26.320000000000000001");
    }

    @Test
    void semCorrelacaoNaoMandaOCabecalho() {
        E2.responderArquivo(SELIC, 200, "indicadores-atuais.json");
        cliente.selic(null);
        assertThat(E2.pedidos(SELIC).getFirst().containsHeader("X-Correlation-Id")).isFalse();
    }

    @ParameterizedTest
    @ValueSource(strings = {"vazia", "nao-json", "html", "sem-valor", "valor-texto", "sem-meta", "data-invalida", "404"})
    void respostaForaDoFormatoEhInesperada(String caso) {
        String boa = Repositorio.recurso("e2/observacoes-20749.json");
        switch (caso) {
            case "vazia" -> E2.responderArquivo(VEICULOS, 200, "observacoes-vazia.json");
            case "nao-json" -> E2.responderJson(VEICULOS, 200, "{\"dados\": corpo-secreto-do-e2");
            case "html" -> E2.responder(VEICULOS, aResponse().withStatus(200).withHeader("Content-Type", "text/html")
                    .withBody("<html>Requisição inválida! corpo-secreto-do-e2</html>"));
            case "sem-valor" -> E2.responderJson(VEICULOS, 200, boa.replace("\"valor\": 26.32", "\"outro\": 1"));
            case "valor-texto" -> E2.responderJson(VEICULOS, 200, boa.replace("\"valor\": 26.32", "\"valor\": \"26.32\""));
            case "sem-meta" -> E2.responderJson(VEICULOS, 200, boa.replace("\"meta\"", "\"metadados\""));
            case "data-invalida" -> E2.responderJson(VEICULOS, 200, boa.replace("2026-10-01", "01/10/2026"));
            default -> E2.responderArquivo(VEICULOS, 404, "serie-fora-do-catalogo-404.json");
        }
        assertErro(() -> cliente.ultimaObservacao("20749", "c"), RespostaInesperadaDaFonte.class);
    }

    @Test
    void selicForaDoFormatoEhInesperada() {
        E2.responderJson(SELIC, 200, Repositorio.recurso("e2/indicadores-atuais.json").replace("\"selic_meta\"", "\"selic\""));
        assertErro(() -> cliente.selic("c"), RespostaInesperadaDaFonte.class);
    }

    @ParameterizedTest
    @CsvSource({"502, problema-502.json", "500, problema-502.json", "503, problema-502.json"})
    void falhaDoE2EhIndisponivel(int status, String arquivo) {
        E2.responderArquivo(VEICULOS, status, arquivo);
        assertErro(() -> cliente.ultimaObservacao("20749", "c"), FonteIndisponivel.class);
    }

    @Test
    void conexaoRecusadaEhIndisponivel() throws Exception {
        int portaFechada;
        try (var socket = new ServerSocket(0)) {
            portaFechada = socket.getLocalPort();
        }
        var semE2 = new ClienteSeries("http://127.0.0.1:" + portaFechada, Duration.ofMillis(300));
        assertErro(() -> semE2.selic("c"), FonteIndisponivel.class);
    }

    @Test
    void status504DoE2EhLento() {
        E2.responderArquivo(VEICULOS, 504, "problema-504.json");
        assertErro(() -> cliente.ultimaObservacao("20749", "c"), FonteLenta.class);
    }

    @Test
    void prazoEstouradoEhLentoEDesisteNoPrazo() {
        E2.responder(SELIC, aResponse().withStatus(200).withHeader("Content-Type", "application/json")
                .withBody(Repositorio.recurso("e2/indicadores-atuais.json")).withFixedDelay(3_000));
        long inicio = System.nanoTime();
        assertErro(() -> cliente.selic("c"), FonteLenta.class);
        assertThat(Duration.ofNanos(System.nanoTime() - inicio)).isLessThan(Duration.ofMillis(2_300));
    }

    @Test
    void naoTentaDeNovo() {
        E2.responderArquivo(VEICULOS, 502, "problema-502.json");
        assertErro(() -> cliente.ultimaObservacao("20749", "c"), FonteIndisponivel.class);
        assertThat(E2.pedidos(VEICULOS)).hasSize(1);
    }

    /** O tipo do erro, e o detail fala do serviço de séries sem repassar o corpo do E2. */
    static void assertErro(Runnable chamada, Class<? extends ErroDominio> tipo) {
        assertThatThrownBy(chamada::run).isInstanceOf(tipo).satisfies(erro -> {
            assertThat(erro.getMessage()).contains("serviço de séries").doesNotContain("corpo-secreto-do-e2")
                    .doesNotContain("<html");
        });
    }
}
