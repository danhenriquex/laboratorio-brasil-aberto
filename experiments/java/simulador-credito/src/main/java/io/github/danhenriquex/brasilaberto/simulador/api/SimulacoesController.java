package io.github.danhenriquex.brasilaberto.simulador.api;

import io.github.danhenriquex.brasilaberto.simulador.dominio.Simulador;
import io.github.danhenriquex.brasilaberto.simulador.operacao.FiltroCorrelacao;
import jakarta.servlet.http.HttpServletRequest;
import java.util.Map;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

/**
 * As rotas de cálculo. O corpo chega cru (texto) e é lido pelo LeitorPedido, para que toda recusa saia como
 * {@code entrada-invalida} com a lista de campos, e nenhum número passe por double.
 */
@RestController
public class SimulacoesController {

    private final LeitorPedido leitor;
    private final Simulador simulador;

    public SimulacoesController(LeitorPedido leitor, Simulador simulador) {
        this.leitor = leitor;
        this.simulador = simulador;
    }

    @PostMapping(path = "/v1/simulacoes", consumes = MediaType.APPLICATION_JSON_VALUE)
    public Map<String, Object> simular(@RequestBody(required = false) String corpo, HttpServletRequest pedido) {
        return Apresentacao.resposta(simulador.simular(leitor.lerSimulacao(corpo), correlacao(pedido)));
    }

    @PostMapping(path = "/v1/simulacoes/comparacao", consumes = MediaType.APPLICATION_JSON_VALUE)
    public Map<String, Object> comparar(@RequestBody(required = false) String corpo, HttpServletRequest pedido) {
        return Apresentacao.resposta(simulador.comparar(leitor.lerComparacao(corpo), correlacao(pedido)));
    }

    private static String correlacao(HttpServletRequest pedido) {
        return (String) pedido.getAttribute(FiltroCorrelacao.ATRIBUTO);
    }
}
