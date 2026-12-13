package io.github.danhenriquex.brasilaberto.simulador.taxas;

import io.github.danhenriquex.brasilaberto.simulador.erros.FonteIndisponivel;
import io.github.danhenriquex.brasilaberto.simulador.erros.FonteLenta;
import io.github.danhenriquex.brasilaberto.simulador.erros.RespostaInesperadaDaFonte;
import java.io.IOException;
import java.math.BigDecimal;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.function.BiConsumer;
import tools.jackson.core.JacksonException;
import tools.jackson.core.StreamReadFeature;
import tools.jackson.databind.DeserializationFeature;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Cliente do serviço de séries do laboratório (E2), R7: prazo total por consulta, repasse da correlação, uma
 * chamada só (sem nova tentativa) e a classificação das falhas. Os números são lidos pelo texto, como
 * {@code BigDecimal} (R3). As mensagens de erro nunca carregam o corpo devolvido pelo E2.
 */
public class ClienteSeries {

    public static final String USER_AGENT = "laboratorio-brasil-aberto-simulador-credito/0.1.0";
    static final String SERIE_SELIC = "432";

    private static final JsonMapper JSON = JsonMapper.builder()
            .enable(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS)
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .build();

    /** O valor publicado (em % a.a.), a data de referência e a procedência dada pelo E2. */
    public record Leitura(BigDecimal valor, LocalDate dataReferencia, String nomeSerie, Origem origem) {}

    /**
     * A procedência do E2 ({@code coletadoEm} é a coleta do E2 no Banco Central) e a URL do E2 consultada.
     */
    public record Origem(String fonte, String urlFonte, String urlDocumentacao, String licenca, Instant coletadoEm,
            boolean desatualizado, String urlConsultada) {}

    private final String base;
    private final Duration prazo;
    private final BiConsumer<String, Double> aoMedir;
    private final HttpClient http;

    public ClienteSeries(String base, Duration prazo) {
        this(base, prazo, (recurso, segundos) -> {});
    }

    public ClienteSeries(String base, Duration prazo, BiConsumer<String, Double> aoMedir) {
        this.base = base;
        this.prazo = prazo;
        this.aoMedir = aoMedir;
        this.http = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(prazo)
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }

    /** A meta Selic (série 432) de {@code GET /v1/indicadores/atuais}. */
    public Leitura selic(String correlacao) {
        String url = base + "/v1/indicadores/atuais";
        JsonNode corpo = buscar(url, "indicadores_atuais", correlacao);
        try {
            JsonNode selic = campo(campo(corpo, "dados"), "selic_meta");
            JsonNode serie = campo(selic, "serie");
            if (!SERIE_SELIC.equals(texto(serie, "codigo"))) {
                throw new FormaInesperada("selic_meta não é a série 432");
            }
            Origem origem = origem(campo(corpo, "meta"), url, "bcdata.sgs." + SERIE_SELIC + "/");
            return new Leitura(numero(selic, "valor"), data(selic, "data_referencia"), texto(serie, "nome"), origem);
        } catch (FormaInesperada erro) {
            throw inesperada(erro);
        }
    }

    /** A última observação (por data) de {@code GET /v1/series/{codigo}/observacoes}, sem período (R7). */
    public Leitura ultimaObservacao(String codigo, String correlacao) {
        String url = base + "/v1/series/" + codigo + "/observacoes";
        JsonNode corpo = buscar(url, "observacoes", correlacao);
        try {
            JsonNode dados = campo(corpo, "dados");
            JsonNode serie = campo(dados, "serie");
            if (!codigo.equals(texto(serie, "codigo"))) {
                throw new FormaInesperada("o E2 devolveu outra série");
            }
            JsonNode lista = campo(dados, "observacoes");
            if (!lista.isArray()) {
                throw new FormaInesperada("observacoes não é uma lista");
            }
            record Observacao(LocalDate data, BigDecimal valor) {}
            List<Observacao> observacoes = new ArrayList<>();
            for (JsonNode o : lista) {
                observacoes.add(new Observacao(data(o, "data"), numero(o, "valor")));
            }
            // O SGS nem sempre devolve em ordem (sondagem do E5): ordena antes de pegar a última.
            Observacao ultima = observacoes.stream().max(Comparator.comparing(Observacao::data))
                    .orElseThrow(() -> new FormaInesperada("nenhuma observação no período padrão"));
            Origem origem = origem(campo(corpo, "meta"), url, null);
            return new Leitura(ultima.valor(), ultima.data(), texto(serie, "nome"), origem);
        } catch (FormaInesperada erro) {
            throw inesperada(erro);
        }
    }

    // --- HTTP ---

    private JsonNode buscar(String url, String recurso, String correlacao) {
        HttpRequest.Builder pedido = HttpRequest.newBuilder(URI.create(url))
                .header("User-Agent", USER_AGENT)
                .header("Accept", "application/json")
                .GET();
        if (correlacao != null) {
            pedido.header("X-Correlation-Id", correlacao);
        }
        long inicio = System.nanoTime();
        HttpResponse<byte[]> resposta;
        try {
            resposta = http.sendAsync(pedido.build(), HttpResponse.BodyHandlers.ofByteArray())
                    .orTimeout(prazo.toMillis(), TimeUnit.MILLISECONDS)
                    .get();
        } catch (InterruptedException erro) {
            Thread.currentThread().interrupt();
            throw new FonteIndisponivel("a consulta ao serviço de séries (E2) foi interrompida");
        } catch (ExecutionException erro) {
            Throwable causa = erro.getCause();
            if (causa instanceof TimeoutException || causa instanceof HttpTimeoutException) {
                throw new FonteLenta("o serviço de séries (E2) não respondeu em " + segundos() + " s");
            }
            throw new FonteIndisponivel(causa instanceof IOException
                    ? "não foi possível conectar ao serviço de séries (E2)"
                    : "falha ao consultar o serviço de séries (E2)");
        } finally {
            aoMedir.accept(recurso, (System.nanoTime() - inicio) / 1e9);
        }

        int status = resposta.statusCode();
        if (status == 504) {
            throw new FonteLenta("o serviço de séries (E2) respondeu que o Banco Central demorou (status 504)");
        }
        if (status >= 500 || status == 429) {
            throw new FonteIndisponivel("o serviço de séries (E2) respondeu com status " + status);
        }
        if (status != 200) {
            // 404 é série fora do catálogo do E2: erro de configuração, não do pedido (R7).
            throw new RespostaInesperadaDaFonte("o serviço de séries (E2) respondeu com status " + status);
        }
        try {
            return JSON.readTree(resposta.body());
        } catch (JacksonException erro) {
            throw new RespostaInesperadaDaFonte("o serviço de séries (E2) respondeu um conteúdo que não é JSON");
        }
    }

    private String segundos() {
        double s = prazo.toMillis() / 1000.0;
        return s == Math.floor(s) ? String.valueOf((long) s) : String.valueOf(s);
    }

    // --- leitura ---

    /** Forma inesperada da resposta do E2. */
    private static final class FormaInesperada extends RuntimeException {
        FormaInesperada(String motivo) {
            super(motivo, null, false, false);
        }
    }

    private static RespostaInesperadaDaFonte inesperada(FormaInesperada erro) {
        return new RespostaInesperadaDaFonte(
                "o serviço de séries (E2) respondeu fora do formato esperado (" + erro.getMessage() + ")");
    }

    private static JsonNode campo(JsonNode objeto, String chave) {
        if (objeto == null || !objeto.isObject() || !objeto.has(chave) || objeto.get(chave).isNull()) {
            throw new FormaInesperada("campo obrigatório ausente: " + chave);
        }
        return objeto.get(chave);
    }

    private static String texto(JsonNode objeto, String chave) {
        JsonNode valor = campo(objeto, chave);
        if (!valor.isString() || valor.stringValue().isBlank()) {
            throw new FormaInesperada("campo " + chave + " vazio ou não textual");
        }
        return valor.stringValue();
    }

    private static boolean logico(JsonNode objeto, String chave) {
        JsonNode valor = campo(objeto, chave);
        if (!valor.isBoolean()) {
            throw new FormaInesperada("campo " + chave + " não é verdadeiro ou falso");
        }
        return valor.booleanValue();
    }

    private static BigDecimal numero(JsonNode objeto, String chave) {
        JsonNode valor = campo(objeto, chave);
        if (!valor.isNumber()) {
            throw new FormaInesperada("campo " + chave + " não é número");
        }
        return valor.decimalValue();
    }

    private static LocalDate data(JsonNode objeto, String chave) {
        String texto = texto(objeto, chave);
        try {
            if (texto.length() != 10) {
                throw new DateTimeParseException("tamanho", texto, 0);
            }
            return LocalDate.parse(texto);
        } catch (DateTimeParseException erro) {
            throw new FormaInesperada("campo " + chave + " fora do formato AAAA-MM-DD");
        }
    }

    private static Instant instante(JsonNode objeto, String chave) {
        try {
            return Instant.parse(texto(objeto, chave));
        } catch (DateTimeParseException erro) {
            throw new FormaInesperada("campo " + chave + " não é um instante");
        }
    }

    /**
     * A procedência do E2. Quando a resposta reúne várias consultas (os indicadores atuais), usa a da série
     * pedida, identificada pelo trecho {@code consultaDe} da URL da fonte.
     */
    private static Origem origem(JsonNode meta, String urlConsultada, String consultaDe) {
        String urlFonte = texto(meta, "url_fonte");
        Instant coletadoEm = instante(meta, "coletado_em");
        boolean desatualizado = logico(meta, "desatualizado");
        JsonNode consultas = campo(meta, "consultas");
        if (!consultas.isArray() || consultas.isEmpty()) {
            throw new FormaInesperada("meta.consultas vazia");
        }
        if (consultaDe != null) {
            for (JsonNode consulta : consultas) {
                if (texto(consulta, "url_fonte").contains(consultaDe)) {
                    urlFonte = texto(consulta, "url_fonte");
                    coletadoEm = instante(consulta, "coletado_em");
                    desatualizado = logico(consulta, "desatualizado");
                }
            }
        }
        return new Origem(texto(meta, "fonte"), urlFonte, texto(meta, "url_documentacao"), texto(meta, "licenca"),
                coletadoEm, desatualizado, urlConsultada);
    }
}
