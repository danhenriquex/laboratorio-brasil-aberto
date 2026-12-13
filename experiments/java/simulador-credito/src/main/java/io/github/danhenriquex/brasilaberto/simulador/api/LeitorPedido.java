package io.github.danhenriquex.brasilaberto.simulador.api;

import io.github.danhenriquex.brasilaberto.simulador.dominio.AliquotasIof;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Dinheiro;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Limites;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Modalidades;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.CarenciaPedido;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.Efeito;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.FormaPagamento;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.IofPedido;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.JurosCarencia;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.PagamentoExtraPedido;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.Periodo;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.SeguroPedido;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.Sistema;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.TarifaPedido;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.TaxaInformada;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.TaxaMediaMercado;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.TaxaPedido;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.TaxaSelic;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.TipoSeguro;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Pedido.Tomador;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Percentual;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Taxas;
import io.github.danhenriquex.brasilaberto.simulador.erros.EntradaInvalida;
import io.github.danhenriquex.brasilaberto.simulador.erros.EntradaInvalida.Erro;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.function.Function;
import tools.jackson.core.JacksonException;
import tools.jackson.core.StreamReadFeature;
import tools.jackson.databind.DeserializationFeature;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Lê o corpo cru de um pedido de simulação e valida todas as regras do data-model antes de qualquer cálculo ou
 * consulta ao E2 (FR-029). Acumula todos os erros e lança uma única {@link EntradaInvalida} com a lista.
 *
 * <p>Números JSON são lidos pelo texto original como {@link BigDecimal}, nunca por {@code double} (R3).
 */
public final class LeitorPedido {

    public static final ZoneId FUSO = ZoneId.of("America/Sao_Paulo");

    private static final JsonMapper JSON = JsonMapper.builder()
            .enable(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS)
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .build();

    private static final Set<String> CAMPOS = Set.of("valor", "prazo_meses", "sistema", "data_contratacao", "taxa",
            "tomador", "iof", "seguro", "tarifas", "carencia", "pagamentos_extras");

    private final Clock relogio;
    private final Limites limites;

    public LeitorPedido(Clock relogio) {
        this(relogio, Limites.PADRAO);
    }

    /** {@code limites}: os da configuração (FR-030). */
    public LeitorPedido(Clock relogio, Limites limites) {
        this.relogio = relogio;
        this.limites = limites;
    }

    /** Pedido de {@code POST /v1/simulacoes}: {@code sistema} obrigatório. */
    public Pedido lerSimulacao(String corpo) {
        return new Leitura(raiz(corpo), true).ler();
    }

    /** Pedido de {@code POST /v1/simulacoes/comparacao}: sem {@code sistema}. */
    public Pedido lerComparacao(String corpo) {
        return new Leitura(raiz(corpo), false).ler();
    }

    private static JsonNode raiz(String corpo) {
        if (corpo == null || corpo.isBlank()) {
            throw new EntradaInvalida("", "o corpo do pedido está vazio; envie um objeto JSON");
        }
        JsonNode raiz;
        try {
            raiz = JSON.readTree(corpo);
        } catch (JacksonException erro) {
            throw new EntradaInvalida("", "o corpo do pedido não é um JSON válido");
        }
        if (raiz == null || !raiz.isObject()) {
            throw new EntradaInvalida("", "o corpo do pedido precisa ser um objeto JSON");
        }
        return raiz;
    }

    /** Uma leitura: guarda os erros encontrados até o fim. */
    private final class Leitura {

        private final JsonNode raiz;
        private final boolean comSistema;
        private final List<Erro> erros = new ArrayList<>();

        Leitura(JsonNode raiz, boolean comSistema) {
            this.raiz = raiz;
            this.comSistema = comSistema;
        }

        Pedido ler() {
            Set<String> permitidos = new HashSet<>(CAMPOS);
            if (!comSistema) {
                permitidos.remove("sistema");
            }
            desconhecidos(raiz, "", permitidos);

            BigDecimal valor = dinheiro(raiz.get("valor"), "valor", true);
            if (valor != null && (valor.compareTo(limites.valorMin()) < 0 || valor.compareTo(limites.valorMax()) > 0)) {
                erro("valor", "precisa estar entre " + Dinheiro.formatar(limites.valorMin()) + " e " + Dinheiro.formatar(limites.valorMax()));
                valor = null;
            }
            Integer prazo = inteiro(raiz.get("prazo_meses"), "prazo_meses", Limites.PRAZO_MIN, limites.prazoMax(), true);
            Sistema sistema = comSistema ? enumeracao(raiz.get("sistema"), "sistema", Sistema.values(), Sistema::codigo, true) : null;
            LocalDate data = data(raiz.get("data_contratacao"));
            Tomador tomador = enumeracao(raiz.get("tomador"), "tomador", Tomador.values(), Tomador::codigo, false);
            if (tomador == null) {
                tomador = Tomador.PESSOA_FISICA;
            }
            TaxaPedido taxa = taxa(raiz.get("taxa"), tomador);
            IofPedido iof = iof(raiz.get("iof"), tomador, data);
            SeguroPedido seguro = seguro(raiz.get("seguro"));
            List<TarifaPedido> tarifas = tarifas(raiz.get("tarifas"));
            CarenciaPedido carencia = carencia(raiz.get("carencia"), prazo);
            List<PagamentoExtraPedido> extras = extras(raiz.get("pagamentos_extras"), prazo, carencia);
            if (valor != null && tarifas != null) {
                BigDecimal aVista = tarifas.stream().filter(t -> t.formaPagamento() == FormaPagamento.A_VISTA)
                        .map(TarifaPedido::valor).reduce(BigDecimal.ZERO, BigDecimal::add);
                if (aVista.compareTo(valor) >= 0) {
                    erro("tarifas", "as tarifas à vista consomem todo o valor desejado; o valor liberado seria zero ou negativo");
                }
            }

            if (!erros.isEmpty()) {
                throw new EntradaInvalida(erros);
            }
            return new Pedido(valor, prazo, sistema, data, taxa, tomador, iof, seguro, tarifas, carencia, extras);
        }

        private void erro(String campo, String mensagem) {
            erros.add(new Erro(campo, mensagem));
        }

        private boolean ausente(JsonNode no) {
            return no == null || no.isNull();
        }

        private void desconhecidos(JsonNode objeto, String prefixo, Set<String> permitidos) {
            for (String nome : objeto.propertyNames()) {
                if (!permitidos.contains(nome)) {
                    erro(prefixo + nome, "campo desconhecido");
                }
            }
        }

        private boolean objeto(JsonNode no, String campo, Set<String> permitidos) {
            if (!no.isObject()) {
                erro(campo, "precisa ser um objeto");
                return false;
            }
            desconhecidos(no, campo + ".", permitidos);
            return true;
        }

        private BigDecimal dinheiro(JsonNode no, String campo, boolean obrigatorio) {
            if (ausente(no)) {
                if (obrigatorio) {
                    erro(campo, "obrigatório");
                }
                return null;
            }
            try {
                if (no.isString()) {
                    return Dinheiro.ler(no.stringValue(), limites.casasDinheiro());
                }
                if (no.isNumber()) {
                    return Dinheiro.ler(no.decimalValue(), limites.casasDinheiro());
                }
                erro(campo, "precisa ser um valor em reais, como \"1234.50\"");
            } catch (IllegalArgumentException | ArithmeticException e) {
                erro(campo, e.getMessage());
            }
            return null;
        }

        private BigDecimal percentual(JsonNode no, String campo, boolean obrigatorio) {
            if (ausente(no)) {
                if (obrigatorio) {
                    erro(campo, "obrigatório");
                }
                return null;
            }
            try {
                if (no.isString()) {
                    return Percentual.ler(no.stringValue(), limites.casasTaxa());
                }
                if (no.isNumber()) {
                    return Percentual.ler(no.decimalValue(), limites.casasTaxa());
                }
                erro(campo, "precisa ser uma taxa em percentual, como \"1.99\"");
            } catch (IllegalArgumentException | ArithmeticException e) {
                erro(campo, e.getMessage());
            }
            return null;
        }

        private Integer inteiro(JsonNode no, String campo, int min, int max, boolean obrigatorio) {
            if (ausente(no)) {
                if (obrigatorio) {
                    erro(campo, "obrigatório");
                }
                return null;
            }
            if (!no.isIntegralNumber() || !no.canConvertToInt() || no.intValue() < min || no.intValue() > max) {
                erro(campo, "precisa ser um inteiro de " + min + " a " + max);
                return null;
            }
            return no.intValue();
        }

        private <E extends Enum<E>> E enumeracao(JsonNode no, String campo, E[] valores, Function<E, String> codigo, boolean obrigatorio) {
            if (ausente(no)) {
                if (obrigatorio) {
                    erro(campo, "obrigatório");
                }
                return null;
            }
            if (no.isString()) {
                for (E valor : valores) {
                    if (codigo.apply(valor).equals(no.stringValue())) {
                        return valor;
                    }
                }
            }
            erro(campo, "precisa ser um destes: " + String.join(", ", Arrays.stream(valores).map(codigo).toList()));
            return null;
        }

        private LocalDate data(JsonNode no) {
            LocalDate hoje = LocalDate.now(relogio.withZone(FUSO));
            if (ausente(no)) {
                return hoje;
            }
            LocalDate data = null;
            if (no.isString() && no.stringValue().matches("\\d{4}-\\d{2}-\\d{2}")) {
                try {
                    data = LocalDate.parse(no.stringValue());
                } catch (DateTimeParseException e) {
                    // cai na mensagem abaixo
                }
            }
            if (data == null) {
                erro("data_contratacao", "precisa ser uma data AAAA-MM-DD");
                return null;
            }
            LocalDate max = hoje.plusYears(1);
            if (data.isBefore(Limites.DATA_MIN) || data.isAfter(max)) {
                erro("data_contratacao", "precisa estar entre " + Limites.DATA_MIN + " e " + max + " (hoje mais um ano)");
                return null;
            }
            return data;
        }

        private TaxaPedido taxa(JsonNode no, Tomador tomador) {
            if (ausente(no)) {
                erro("taxa", "obrigatório; use exatamente uma forma: informada, selic ou media_mercado");
                return null;
            }
            if (!no.isObject()) {
                erro("taxa", "precisa ser um objeto com exatamente uma forma: informada, selic ou media_mercado");
                return null;
            }
            JsonNode forma = no.get("forma");
            String nome = forma != null && forma.isString() ? forma.stringValue() : null;
            if (nome == null || !List.of("informada", "selic", "media_mercado").contains(nome)) {
                erro("taxa", "precisa ter exatamente uma forma: informada, selic ou media_mercado");
                return null;
            }
            switch (nome) {
                case "informada" -> {
                    desconhecidos(no, "taxa.", Set.of("forma", "valor", "periodo"));
                    BigDecimal valor = percentual(no.get("valor"), "taxa.valor", true);
                    Periodo periodo = enumeracao(no.get("periodo"), "taxa.periodo",
                            new Periodo[] {Periodo.MENSAL, Periodo.ANUAL}, p -> p.name().toLowerCase(), true);
                    if (valor != null && valor.signum() < 0) {
                        erro("taxa.valor", "precisa ser maior ou igual a 0");
                        return null;
                    }
                    if (valor == null || periodo == null) {
                        return null;
                    }
                    BigDecimal mensal = periodo == Periodo.MENSAL
                            ? Percentual.paraFracao(valor)
                            : Taxas.mensalDeAnual(Percentual.paraFracao(valor));
                    if (mensal.compareTo(limites.taxaMensalMax()) > 0) {
                        erro("taxa.valor", "a taxa mensal resultante passa do limite de " + limites.taxaMensalMaxTexto() + "% ao mês");
                        return null;
                    }
                    return new TaxaInformada(valor, periodo);
                }
                case "selic" -> {
                    desconhecidos(no, "taxa.", Set.of("forma", "spread"));
                    BigDecimal spread = percentual(no.get("spread"), "taxa.spread", false);
                    return new TaxaSelic(spread == null ? BigDecimal.ZERO : spread);
                }
                default -> {
                    desconhecidos(no, "taxa.", Set.of("forma", "modalidade", "spread"));
                    BigDecimal spread = percentual(no.get("spread"), "taxa.spread", false);
                    JsonNode modalidade = no.get("modalidade");
                    String id = modalidade != null && modalidade.isString() ? modalidade.stringValue() : null;
                    var encontrada = id == null ? java.util.Optional.<Modalidades.Modalidade>empty() : Modalidades.mediaMercado(id);
                    if (encontrada.isEmpty()) {
                        erro("taxa.modalidade", "precisa ser uma destas: " + String.join(", ", Modalidades.idsMediaMercado())
                                + " (veja GET /v1/modalidades)");
                        return null;
                    }
                    if (encontrada.get().tomador() != tomador) {
                        erro("taxa.modalidade", "a modalidade " + id + " é de " + encontrada.get().tomador().codigo()
                                + ", e o tomador é " + tomador.codigo());
                        return null;
                    }
                    return new TaxaMediaMercado(id, spread == null ? BigDecimal.ZERO : spread);
                }
            }
        }

        private IofPedido iof(JsonNode no, Tomador tomador, LocalDate data) {
            if (ausente(no)) {
                return null;
            }
            if (!objeto(no, "iof", Set.of("forma_pagamento", "isento"))) {
                return null;
            }
            boolean isento = false;
            JsonNode isentoNo = no.get("isento");
            if (!ausente(isentoNo)) {
                if (!isentoNo.isBoolean()) {
                    erro("iof.isento", "precisa ser true ou false");
                    return null;
                }
                isento = isentoNo.booleanValue();
            }
            FormaPagamento forma = enumeracao(no.get("forma_pagamento"), "iof.forma_pagamento", FormaPagamento.values(),
                    FormaPagamento::codigo, !isento);
            if (!isento && forma == null) {
                return null;
            }
            if (!isento && data != null) {
                var recusa = AliquotasIof.recusa(tomador, data);
                if (recusa.isPresent()) {
                    erro("data_contratacao", recusa.get());
                    return null;
                }
            }
            return new IofPedido(forma, isento);
        }

        private SeguroPedido seguro(JsonNode no) {
            if (ausente(no)) {
                return null;
            }
            if (!objeto(no, "seguro", Set.of("tipo", "valor"))) {
                return null;
            }
            TipoSeguro tipo = enumeracao(no.get("tipo"), "seguro.tipo", TipoSeguro.values(), t -> t.name().toLowerCase(), true);
            if (tipo == null) {
                return null;
            }
            if (tipo == TipoSeguro.FIXO) {
                BigDecimal valor = dinheiro(no.get("valor"), "seguro.valor", true);
                if (valor != null && (valor.compareTo(Limites.SEGURO_FIXO_MIN) < 0 || valor.compareTo(Limites.SEGURO_FIXO_MAX) > 0)) {
                    erro("seguro.valor", "o seguro fixo precisa estar entre 0.01 e 100000.00 por mês");
                    return null;
                }
                return valor == null ? null : new SeguroPedido(tipo, valor);
            }
            BigDecimal valor = percentual(no.get("valor"), "seguro.valor", true);
            if (valor != null && (valor.compareTo(Limites.SEGURO_PERCENTUAL_MIN) < 0 || valor.compareTo(Limites.SEGURO_PERCENTUAL_MAX) > 0)) {
                erro("seguro.valor", "o seguro percentual precisa estar entre 0.000001 e 5.000000 (% do saldo ao mês)");
                return null;
            }
            return valor == null ? null : new SeguroPedido(tipo, valor);
        }

        private List<TarifaPedido> tarifas(JsonNode no) {
            if (ausente(no)) {
                return List.of();
            }
            if (!no.isArray() || no.size() > limites.tarifasMax()) {
                erro("tarifas", "precisa ser uma lista de até " + limites.tarifasMax() + (limites.tarifasMax() == 1 ? " tarifa" : " tarifas"));
                return null;
            }
            List<TarifaPedido> lista = new ArrayList<>();
            boolean falhou = false;
            for (int i = 0; i < no.size(); i++) {
                String campo = "tarifas[" + i + "]";
                JsonNode item = no.get(i);
                if (!objeto(item, campo, Set.of("nome", "valor", "forma_pagamento"))) {
                    falhou = true;
                    continue;
                }
                JsonNode nomeNo = item.get("nome");
                String nome = nomeNo != null && nomeNo.isString() ? nomeNo.stringValue().strip() : null;
                if (nome == null || nome.isEmpty() || nome.length() > Limites.NOME_TARIFA_MAX) {
                    erro(campo + ".nome", "precisa ser um texto de 1 a 60 caracteres");
                    nome = null;
                }
                BigDecimal valor = dinheiro(item.get("valor"), campo + ".valor", true);
                if (valor != null && (valor.compareTo(Limites.TARIFA_MIN) < 0 || valor.compareTo(Limites.TARIFA_MAX) > 0)) {
                    erro(campo + ".valor", "precisa estar entre 0.01 e 1000000.00");
                    valor = null;
                }
                FormaPagamento forma = enumeracao(item.get("forma_pagamento"), campo + ".forma_pagamento",
                        FormaPagamento.values(), FormaPagamento::codigoTarifa, true);
                if (nome == null || valor == null || forma == null) {
                    falhou = true;
                } else {
                    lista.add(new TarifaPedido(nome, valor, forma));
                }
            }
            return falhou ? null : lista;
        }

        private CarenciaPedido carencia(JsonNode no, Integer prazo) {
            if (ausente(no)) {
                return null;
            }
            if (!objeto(no, "carencia", Set.of("meses", "juros"))) {
                return null;
            }
            Integer meses = inteiro(no.get("meses"), "carencia.meses", 1, limites.carenciaMax(), true);
            if (meses != null && prazo != null && meses >= prazo) {
                erro("carencia.meses", "precisa ser menor que prazo_meses (" + prazo + ")");
                meses = null;
            }
            JurosCarencia juros = enumeracao(no.get("juros"), "carencia.juros", JurosCarencia.values(), j -> j.name().toLowerCase(), true);
            return meses == null || juros == null ? null : new CarenciaPedido(meses, juros);
        }

        private List<PagamentoExtraPedido> extras(JsonNode no, Integer prazo, CarenciaPedido carencia) {
            if (ausente(no)) {
                return List.of();
            }
            if (!no.isArray() || no.size() > limites.extrasMax()) {
                erro("pagamentos_extras", "precisa ser uma lista de até " + limites.extrasMax()
                        + (limites.extrasMax() == 1 ? " pagamento" : " pagamentos"));
                return null;
            }
            int c = carencia == null ? 0 : carencia.meses();
            List<PagamentoExtraPedido> lista = new ArrayList<>();
            Set<Integer> meses = new HashSet<>();
            boolean falhou = false;
            for (int i = 0; i < no.size(); i++) {
                String campo = "pagamentos_extras[" + i + "]";
                JsonNode item = no.get(i);
                if (!objeto(item, campo, Set.of("mes", "valor", "efeito"))) {
                    falhou = true;
                    continue;
                }
                Integer mes = null;
                if (prazo != null) {
                    int primeiro = c + 1;
                    int ultimo = c + prazo - 1;
                    if (ultimo < primeiro) {
                        erro(campo + ".mes", "com prazo de 1 mês não há parcela antes da última para um pagamento extra");
                    } else {
                        mes = inteiro(item.get("mes"), campo + ".mes", primeiro, ultimo, true);
                    }
                } else {
                    mes = inteiro(item.get("mes"), campo + ".mes", 1, Integer.MAX_VALUE, true);
                }
                if (mes != null && !meses.add(mes)) {
                    erro(campo + ".mes", "já há um pagamento extra depois da parcela " + mes + "; some os valores num só");
                    mes = null;
                }
                BigDecimal valor = dinheiro(item.get("valor"), campo + ".valor", true);
                if (valor != null && valor.compareTo(Limites.EXTRA_MIN) < 0) {
                    erro(campo + ".valor", "precisa ser de pelo menos 0.01");
                    valor = null;
                }
                Efeito efeito = enumeracao(item.get("efeito"), campo + ".efeito", Efeito.values(), e -> e.name().toLowerCase(), true);
                if (mes == null || valor == null || efeito == null) {
                    falhou = true;
                } else {
                    lista.add(new PagamentoExtraPedido(mes, valor, efeito));
                }
            }
            return falhou ? null : lista;
        }
    }
}
