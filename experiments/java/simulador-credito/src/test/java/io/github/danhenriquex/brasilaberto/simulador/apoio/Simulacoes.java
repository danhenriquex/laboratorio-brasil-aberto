package io.github.danhenriquex.brasilaberto.simulador.apoio;

import io.github.danhenriquex.brasilaberto.simulador.api.Apresentacao;
import io.github.danhenriquex.brasilaberto.simulador.api.LeitorPedido;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido;
import io.github.danhenriquex.brasilaberto.simulador.dominio.ResolvedorTaxa;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Simulacao;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Simulador;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Simulações sem Spring nem E2 (só taxa informada), com o resultado no formato JSON do contrato. */
public final class Simulacoes {

    private static final JsonMapper JSON = JsonMapper.builder().build();
    private static final RelogioFalso RELOGIO = new RelogioFalso();
    private static final LeitorPedido LEITOR = new LeitorPedido(RELOGIO);
    public static final Simulador SIMULADOR = new Simulador(new ResolvedorTaxa((t, tomador, c) -> {
        throw new IllegalStateException("estes testes só usam taxa informada");
    }), RELOGIO);

    private Simulacoes() {}

    public static Pedido pedido(JsonNode corpo) {
        return LEITOR.lerSimulacao(JSON.writeValueAsString(corpo));
    }

    public static Simulacao simular(Pedido pedido) {
        return SIMULADOR.simular(pedido, "teste").simulacao();
    }

    /** O {@code dados} que POST /v1/simulacoes devolveria para este pedido. */
    public static JsonNode dados(Pedido pedido) {
        return JSON.valueToTree(Apresentacao.simulacao(simular(pedido)));
    }

    public static JsonNode dados(JsonNode corpo) {
        return dados(pedido(corpo));
    }
}
