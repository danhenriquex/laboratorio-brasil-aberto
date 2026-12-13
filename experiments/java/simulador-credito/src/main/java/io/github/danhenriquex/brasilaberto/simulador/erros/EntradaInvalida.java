package io.github.danhenriquex.brasilaberto.simulador.erros;

import java.util.List;

/**
 * Entrada inválida. Traz a lista de todos os campos recusados (FR-029), que sai em {@code erros} no
 * problem+json. Um erro sem campo (corpo ilegível, por exemplo) tem a lista com um item de campo vazio.
 */
public final class EntradaInvalida extends ErroDominio {

    public record Erro(String campo, String mensagem) {}

    private final List<Erro> erros;

    public EntradaInvalida(List<Erro> erros) {
        super(resumo(erros));
        this.erros = List.copyOf(erros);
    }

    public EntradaInvalida(String campo, String mensagem) {
        this(List.of(new Erro(campo, mensagem)));
    }

    public List<Erro> erros() {
        return erros;
    }

    private static String resumo(List<Erro> erros) {
        if (erros.isEmpty()) {
            throw new IllegalArgumentException("EntradaInvalida sem erros");
        }
        if (erros.size() == 1) {
            Erro e = erros.getFirst();
            return e.campo().isEmpty() ? e.mensagem() : e.campo() + ": " + e.mensagem();
        }
        return erros.size() + " campos recusados; veja a lista em erros";
    }

    @Override
    public String tipo() {
        return "entrada-invalida";
    }

    @Override
    public String titulo() {
        return "Entrada inválida";
    }

    @Override
    public int status() {
        return 400;
    }
}
