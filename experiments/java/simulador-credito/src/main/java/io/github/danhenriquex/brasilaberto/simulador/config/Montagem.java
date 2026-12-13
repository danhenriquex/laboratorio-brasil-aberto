package io.github.danhenriquex.brasilaberto.simulador.config;

import io.github.danhenriquex.brasilaberto.simulador.api.LeitorPedido;
import io.github.danhenriquex.brasilaberto.simulador.dominio.ResolvedorTaxa;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Simulador;
import io.github.danhenriquex.brasilaberto.simulador.operacao.DespachanteSemEco;
import io.github.danhenriquex.brasilaberto.simulador.operacao.FiltroCorrelacao;
import io.github.danhenriquex.brasilaberto.simulador.operacao.Metricas;
import io.github.danhenriquex.brasilaberto.simulador.taxas.CacheTaxas;
import io.github.danhenriquex.brasilaberto.simulador.taxas.ClienteSeries;
import io.github.danhenriquex.brasilaberto.simulador.taxas.TaxasReferencia;
import java.time.Clock;
import java.time.Duration;
import java.util.function.LongSupplier;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.context.request.RequestAttributes;
import org.springframework.web.context.request.RequestContextHolder;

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
    ClienteSeries clienteSeries(Configuracao config, Metricas metricas) {
        return new ClienteSeries(config.seriesUrl(), Duration.ofMillis(Math.round(config.prazoSeriesS() * 1000)),
                (recurso, segundos) -> {
                    metricas.observarSeries(segundos);
                    anotar(FiltroCorrelacao.ATRIBUTO_SERIES_S, segundos, true);
                });
    }

    @Bean
    LeitorPedido leitorPedido(Clock relogio, Configuracao config) {
        return new LeitorPedido(relogio, config.limites().paraDominio());
    }

    @Bean
    Simulador simulador(Clock relogio, ClienteSeries clienteSeries, CacheTaxas cacheTaxas, Metricas metricas, Configuracao config) {
        var referencias = new TaxasReferencia(clienteSeries, cacheTaxas, config.limites().paraDominio(), (chave, resultado) -> {
            metricas.registrarCache(chave, resultado);
            anotar(FiltroCorrelacao.ATRIBUTO_CACHE, resultado, false);
        });
        return new Simulador(new ResolvedorTaxa(referencias), relogio, (operacao, segundos) -> {
            metricas.observarCalculo(Simulador.COMPARACAO.equals(operacao) ? "/v1/simulacoes/comparacao" : "/v1/simulacoes", segundos);
            anotar(FiltroCorrelacao.ATRIBUTO_CALCULO_S, segundos, false);
        });
    }

    /** Anota no pedido HTTP em curso, para a linha do registro (somando, no caso das durações do E2). */
    private static void anotar(String atributo, Object valor, boolean somar) {
        RequestAttributes atributos = RequestContextHolder.getRequestAttributes();
        if (atributos == null) {
            return;
        }
        Object anterior = atributos.getAttribute(atributo, RequestAttributes.SCOPE_REQUEST);
        if (somar && anterior instanceof Double soma && valor instanceof Double novo) {
            valor = soma + novo;
        }
        atributos.setAttribute(atributo, valor, RequestAttributes.SCOPE_REQUEST);
    }
}
