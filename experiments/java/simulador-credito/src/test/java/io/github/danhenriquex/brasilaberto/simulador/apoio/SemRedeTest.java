package io.github.danhenriquex.brasilaberto.simulador.apoio;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.net.ConnectException;
import java.net.InetAddress;
import java.net.URI;
import java.net.UnknownHostException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import org.junit.jupiter.api.Test;

/** A rede está bloqueada nos testes (Constituição IV): nomes externos não são resolvidos. */
class SemRedeTest {

    @Test
    void nomeExternoNaoResolve() {
        int antes = SemRede.RECUSAS.get();
        assertThatThrownBy(() -> InetAddress.getByName("www3.bcb.gov.br")).isInstanceOf(UnknownHostException.class);
        // a JDK reembrulha a exceção só com o nome; o contador prova que a recusa veio deste resolvedor
        assertThat(SemRede.RECUSAS.get()).isGreaterThan(antes);
    }

    @Test
    void httpClientTambemEBloqueado() {
        HttpRequest pedido = HttpRequest.newBuilder(URI.create("https://api.bcb.gov.br/dados/serie/bcdata.sgs.432/dados/ultimos/1")).build();
        int antes = SemRede.RECUSAS.get();
        try (HttpClient cliente = HttpClient.newHttpClient()) {
            assertThatThrownBy(() -> cliente.send(pedido, HttpResponse.BodyHandlers.ofString())).isInstanceOf(ConnectException.class);
        }
        assertThat(SemRede.RECUSAS.get()).isGreaterThan(antes);
    }

    @Test
    void localhostContinuaResolvendo() throws Exception {
        assertThat(InetAddress.getByName("localhost").isLoopbackAddress()).isTrue();
    }
}
