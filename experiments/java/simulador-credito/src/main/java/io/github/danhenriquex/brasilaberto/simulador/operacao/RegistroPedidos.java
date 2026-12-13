package io.github.danhenriquex.brasilaberto.simulador.operacao;

import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.LinkedHashMap;
import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import tools.jackson.databind.json.JsonMapper;

/**
 * Uma linha JSON por pedido no stdout, adaptada do E4. Não registra IP, corpo nem nenhum valor do pedido (valor,
 * taxa, tarifas): só o que descreve o atendimento (FR-035, Constituição VII).
 */
public final class RegistroPedidos {

    public static final String LOGGER = "simulador_credito.pedidos";

    private static final Logger SAIDA = LoggerFactory.getLogger(LOGGER);
    private static final JsonMapper JSON = JsonMapper.builder().build();
    private static final DateTimeFormatter MOMENTO =
            DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss.SSS'Z'").withZone(ZoneOffset.UTC);

    /** O que o pedido fez, além de método, rota e status. Campos nulos quando não houve cálculo ou consulta. */
    public record Atendimento(Double calculoS, Double seriesS, String cache) {}

    private RegistroPedidos() {}

    public static void registrar(String correlacaoId, String metodo, String rota, int status, double duracaoMs,
            Atendimento atendimento) {
        Map<String, Object> campos = new LinkedHashMap<>();
        campos.put("momento", MOMENTO.format(Instant.now()));
        campos.put("nivel", status >= 500 ? "error" : "info");
        campos.put("correlacao_id", correlacaoId);
        campos.put("metodo", metodo);
        campos.put("rota", rota);
        campos.put("status", status);
        campos.put("duracao_ms", arredondar(duracaoMs));
        campos.put("calculo_ms", atendimento.calculoS() == null ? null : arredondar(atendimento.calculoS() * 1000));
        campos.put("consultou_series", atendimento.seriesS() != null);
        campos.put("series_ms", atendimento.seriesS() == null ? null : arredondar(atendimento.seriesS() * 1000));
        campos.put("cache", atendimento.cache());
        String linha = JSON.writeValueAsString(campos);
        if (status >= 500) {
            SAIDA.error(linha);
        } else {
            SAIDA.info(linha);
        }
    }

    private static double arredondar(double ms) {
        return Math.round(ms * 10) / 10.0;
    }
}
