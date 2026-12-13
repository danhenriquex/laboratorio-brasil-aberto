package io.github.danhenriquex.brasilaberto.simulador.config;

import io.github.danhenriquex.brasilaberto.simulador.api.LeitorPedido;
import io.github.danhenriquex.brasilaberto.simulador.dominio.ResolvedorTaxa;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Simulador;
import io.github.danhenriquex.brasilaberto.simulador.erros.ErroInterno;
import io.github.danhenriquex.brasilaberto.simulador.operacao.DespachanteSemEco;
import java.time.Clock;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/** Liga as peças. O domínio não conhece o Spring; só este arquivo e as camadas api e operacao. */
@Configuration
@EnableConfigurationProperties(Configuracao.class)
public class Montagem {

    /** Substitui o DispatcherServlet padrão (mesmo nome de bean) para o TRACE não ecoar o pedido, como no E4. */
    @Bean(name = "dispatcherServlet")
    DespachanteSemEco dispatcherServlet() {
        return new DespachanteSemEco();
    }

    @Bean
    Clock relogio() {
        return Clock.systemUTC();
    }

    @Bean
    LeitorPedido leitorPedido(Clock relogio) {
        return new LeitorPedido(relogio);
    }

    @Bean
    Simulador simulador(Clock relogio) {
        // As taxas de referência (Selic e taxas médias, pelo E2) entram na US4.
        ResolvedorTaxa resolvedor = new ResolvedorTaxa((taxa, tomador, correlacao) -> {
            throw new ErroInterno("taxa de referência ainda não disponível");
        });
        return new Simulador(resolvedor, relogio);
    }
}
