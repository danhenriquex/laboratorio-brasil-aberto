package io.github.danhenriquex.brasilaberto.simulador.apoio;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

/** Arquivos do repositório usados nos testes: o contrato e os casos de referência. */
public final class Repositorio {

    public static final Path RAIZ = raiz();
    public static final Path CONTRATO = RAIZ.resolve("contracts/simulador-credito");

    private Repositorio() {}

    private static Path raiz() {
        Path atual = Path.of("").toAbsolutePath();
        while (atual != null) {
            if (Files.isDirectory(atual.resolve("contracts/simulador-credito"))) {
                return atual;
            }
            atual = atual.getParent();
        }
        throw new IllegalStateException("raiz do repositório não encontrada");
    }

    public static String texto(Path arquivo) {
        try {
            return Files.readString(arquivo, StandardCharsets.UTF_8);
        } catch (IOException erro) {
            throw new UncheckedIOException(erro);
        }
    }

    /** Um recurso de teste em src/test/resources. */
    public static String recurso(String nome) {
        try (var entrada = Repositorio.class.getResourceAsStream("/" + nome)) {
            if (entrada == null) {
                throw new IllegalArgumentException("recurso de teste não encontrado: " + nome);
            }
            return new String(entrada.readAllBytes(), StandardCharsets.UTF_8);
        } catch (IOException erro) {
            throw new UncheckedIOException(erro);
        }
    }
}
