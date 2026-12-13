package io.github.danhenriquex.brasilaberto.simulador.config;

import io.github.danhenriquex.brasilaberto.simulador.api.LeitorPedido;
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
}
