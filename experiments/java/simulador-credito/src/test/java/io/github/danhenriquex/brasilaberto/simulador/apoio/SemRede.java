package io.github.danhenriquex.brasilaberto.simulador.apoio;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolverProvider;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

/**
 * Bloqueia a rede nos testes (Constituição IV): só "localhost" é resolvido, e qualquer outro nome falha antes de
 * abrir conexão. Registrado em META-INF/services, vale para toda a suíte, inclusive o HttpClient da JDK, que não
 * usa o ProxySelector padrão. Endereços IP literais não passam pelo resolvedor; os testes só usam 127.0.0.1
 * (o WireMock), e a base dos testes de API aponta o E2 para ele.
 */
public final class SemRede extends InetAddressResolverProvider {

    private static final Set<String> PERMITIDOS = Set.of("localhost");

    /** Quantos nomes foram recusados: prova, nos testes, que este resolvedor está em uso. */
    public static final AtomicInteger RECUSAS = new AtomicInteger();

    @Override
    public InetAddressResolver get(Configuration configuracao) {
        InetAddressResolver padrao = configuracao.builtinResolver();
        return new InetAddressResolver() {
            @Override
            public Stream<InetAddress> lookupByName(String nome, LookupPolicy politica) throws UnknownHostException {
                if (!PERMITIDOS.contains(nome.toLowerCase())) {
                    RECUSAS.incrementAndGet();
                    throw new UnknownHostException("rede bloqueada nos testes: " + nome);
                }
                return padrao.lookupByName(nome, politica);
            }

            @Override
            public String lookupByAddress(byte[] endereco) throws UnknownHostException {
                return padrao.lookupByAddress(endereco);
            }
        };
    }

    @Override
    public String name() {
        return "sem-rede-nos-testes";
    }
}
