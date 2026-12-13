package io.github.danhenriquex.brasilaberto.simulador.apoio;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Os casos gerados pelo gerador independente em Python (contracts/simulador-credito/casos-referencia, R15). */
public final class CasosReferencia {

    public static final Path PASTA = Repositorio.CONTRATO.resolve("casos-referencia");
    private static final JsonMapper JSON = JsonMapper.builder().build();

    public record Caso(String nome, String origem, JsonNode pedido, JsonNode esperado) {
        @Override
        public String toString() {
            return nome;
        }
    }

    private CasosReferencia() {}

    public static List<Caso> todos() {
        try (Stream<Path> arquivos = Files.list(PASTA)) {
            return arquivos.filter(a -> a.toString().endsWith(".json")).sorted().map(CasosReferencia::ler).toList();
        } catch (IOException erro) {
            throw new UncheckedIOException(erro);
        }
    }

    public static Caso caso(String nome) {
        return ler(PASTA.resolve(nome + ".json"));
    }

    private static Caso ler(Path arquivo) {
        JsonNode no = JSON.readTree(Repositorio.texto(arquivo));
        return new Caso(no.get("caso").asString(), no.get("origem").asString(), no.get("pedido"), no.get("esperado"));
    }
}
