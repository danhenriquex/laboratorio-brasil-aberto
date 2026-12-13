package io.github.danhenriquex.brasilaberto.simulador.operacao;

import io.github.danhenriquex.brasilaberto.simulador.api.TratadorDeErros;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.UUID;
import java.util.regex.Pattern;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.web.servlet.HandlerMapping;

/**
 * X-Correlation-Id (ADR 0001): aceita 1 a 64 caracteres em [A-Za-z0-9._-]; senão gera um UUID v4. No fim de
 * cada pedido, registra as métricas e uma linha JSON (US7).
 */
@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public class FiltroCorrelacao extends OncePerRequestFilter {

    public static final String CABECALHO = "X-Correlation-Id";
    public static final String ATRIBUTO = "correlacao_id";
    /** Tempo de cálculo do pedido, em segundos, anotado pelo Simulador (via Montagem). */
    public static final String ATRIBUTO_CALCULO_S = "calculo_s";
    /** Tempo gasto com o E2 no pedido, em segundos, anotado pelo ClienteSeries (via Montagem). */
    public static final String ATRIBUTO_SERIES_S = "series_s";
    /** Uso da cópia guardada da taxa de referência (acerto, falta ou desatualizado). */
    public static final String ATRIBUTO_CACHE = "cache";
    private static final Pattern VALIDO = Pattern.compile("[A-Za-z0-9._-]{1,64}");

    public static String correlacaoDe(String valor) {
        return valor != null && VALIDO.matcher(valor).matches() ? valor : UUID.randomUUID().toString();
    }

    private final Metricas metricas;

    public FiltroCorrelacao(Metricas metricas) {
        this.metricas = metricas;
    }

    @Override
    protected void doFilterInternal(HttpServletRequest pedido, HttpServletResponse resposta, FilterChain cadeia)
            throws ServletException, IOException {
        String correlacao = correlacaoDe(pedido.getHeader(CABECALHO));
        pedido.setAttribute(ATRIBUTO, correlacao);
        resposta.setHeader(CABECALHO, correlacao);
        long inicio = System.nanoTime();
        try {
            cadeia.doFilter(pedido, resposta);
        } finally {
            Object padrao = pedido.getAttribute(HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE);
            String rota = padrao != null ? padrao.toString() : "nao-encontrado";
            metricas.registrarPedido(rota, resposta.getStatus(), (String) pedido.getAttribute(TratadorDeErros.ATRIBUTO_TIPO_ERRO));
            RegistroPedidos.registrar(correlacao, pedido.getMethod(), rota, resposta.getStatus(),
                    (System.nanoTime() - inicio) / 1e6, new RegistroPedidos.Atendimento(
                            (Double) pedido.getAttribute(ATRIBUTO_CALCULO_S), (Double) pedido.getAttribute(ATRIBUTO_SERIES_S),
                            (String) pedido.getAttribute(ATRIBUTO_CACHE)));
        }
    }
}
