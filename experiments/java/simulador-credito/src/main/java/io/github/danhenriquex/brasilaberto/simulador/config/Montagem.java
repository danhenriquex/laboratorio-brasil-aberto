package io.github.danhenriquex.brasilaberto.simulador.config;

import io.github.danhenriquex.brasilaberto.simulador.api.LeitorPedido;
import io.github.danhenriquex.brasilaberto.simulador.dominio.ResolvedorTaxa;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Simulador;
import io.github.danhenriquex.brasilaberto.simulador.operacao.DespachanteSemEco;
import io.github.danhenriquex.brasilaberto.simulador.taxas.CacheTaxas;
import io.github.danhenriquex.brasilaberto.simulador.taxas.ClienteSeries;
import io.github.danhenriquex.brasilaberto.simulador.taxas.TaxasReferencia;
import java.time.Clock;
import java.time.Duration;
import java.util.function.LongSupplier;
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
    LongSupplier monotonico() {
        return System::nanoTime;
    }

    @Bean
    CacheTaxas cacheTaxas(Clock relogio, LongSupplier monotonico, Configuracao config) {
        return new CacheTaxas(relogio, monotonico, Duration.ofMillis(Math.round(config.validadeS() * 1000)));
    }

    @Bean
    ClienteSeries clienteSeries(Configuracao config) {
        return new ClienteSeries(config.seriesUrl(), Duration.ofMillis(Math.round(config.prazoSeriesS() * 1000)));
    }

    @Bean
    LeitorPedido leitorPedido(Clock relogio) {
        return new LeitorPedido(relogio);
    }

    @Bean
    Simulador simulador(Clock relogio, ClienteSeries clienteSeries, CacheTaxas cacheTaxas) {
        return new Simulador(new ResolvedorTaxa(new TaxasReferencia(clienteSeries, cacheTaxas)), relogio);
    }
}
