package io.github.danhenriquex.brasilaberto.simulador.apoio;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.time.LocalDate;
import tools.jackson.databind.JsonNode;

/**
 * As invariantes do data-model (FR-005, SC-004), verificadas sobre o JSON de uma simulação (o {@code dados} de
 * {@code POST /v1/simulacoes}). Cada falha aponta a parcela culpada.
 */
public final class Invariantes {

    private Invariantes() {}

    private static BigDecimal d(JsonNode no) {
        return no == null || no.isNull() ? BigDecimal.ZERO.setScale(2) : new BigDecimal(no.asString());
    }

    public static void verificar(JsonNode dados) {
        JsonNode parcelas = dados.get("parcelas");
        assertThat(parcelas.size()).as("prazo_final_meses").isEqualTo(dados.get("prazo_final_meses").asInt());
        BigDecimal saldo = d(dados.get("valor_financiado"));
        BigDecimal soma = BigDecimal.ZERO;
        BigDecimal juros = BigDecimal.ZERO;
        BigDecimal jurosIncorporados = BigDecimal.ZERO;
        BigDecimal amortizacao = BigDecimal.ZERO;
        BigDecimal seguro = BigDecimal.ZERO;
        BigDecimal extras = BigDecimal.ZERO;
        LocalDate anterior = null;
        for (int k = 0; k < parcelas.size(); k++) {
            JsonNode p = parcelas.get(k);
            String linha = "parcela " + (k + 1) + ": " + p;
            assertThat(p.get("numero").asInt()).as(linha).isEqualTo(k + 1);
            LocalDate vencimento = LocalDate.parse(p.get("vencimento").asString());
            if (anterior != null) {
                assertThat(vencimento).as(linha).isAfter(anterior);
            }
            anterior = vencimento;
            BigDecimal j = d(p.get("juros"));
            BigDecimal jp = d(p.get("juros_pagos"));
            BigDecimal a = d(p.get("amortizacao"));
            BigDecimal s = d(p.get("seguro"));
            BigDecimal e = d(p.get("pagamento_extra"));
            assertThat(a.signum()).as("amortização negativa na " + linha).isGreaterThanOrEqualTo(0);
            assertThat(d(p.get("valor"))).as("valor = juros_pagos + amortizacao + seguro na " + linha).isEqualByComparingTo(jp.add(a).add(s));
            saldo = saldo.add(j.subtract(jp)).subtract(a).subtract(e);
            assertThat(d(p.get("saldo"))).as("saldo encadeado na " + linha).isEqualByComparingTo(saldo);
            assertThat(saldo.signum()).as("saldo negativo na " + linha).isGreaterThanOrEqualTo(0);
            soma = soma.add(d(p.get("valor")));
            juros = juros.add(jp);
            jurosIncorporados = jurosIncorporados.add(j.subtract(jp));
            amortizacao = amortizacao.add(a);
            seguro = seguro.add(s);
            extras = extras.add(e);
        }
        assertThat(saldo).as("saldo final").isEqualByComparingTo("0.00");

        JsonNode t = dados.get("totais");
        BigDecimal tarifas = BigDecimal.ZERO;
        BigDecimal tarifasVista = BigDecimal.ZERO;
        for (JsonNode tarifa : dados.get("tarifas")) {
            tarifas = tarifas.add(d(tarifa.get("valor")));
            if ("a_vista".equals(tarifa.get("forma_pagamento").asString())) {
                tarifasVista = tarifasVista.add(d(tarifa.get("valor")));
            }
        }
        JsonNode iof = dados.get("iof");
        BigDecimal iofTotal = iof == null || iof.isNull() ? BigDecimal.ZERO : d(iof.get("total"));
        BigDecimal iofVista = iof != null && !iof.isNull() && "a_vista".equals(iof.get("forma_pagamento").asString()) ? iofTotal : BigDecimal.ZERO;

        assertThat(d(t.get("juros"))).as("totais.juros").isEqualByComparingTo(juros);
        assertThat(d(t.get("juros_incorporados"))).as("totais.juros_incorporados").isEqualByComparingTo(jurosIncorporados);
        assertThat(d(t.get("amortizacao"))).as("totais.amortizacao").isEqualByComparingTo(amortizacao.add(extras));
        assertThat(d(t.get("amortizacao"))).as("amortização total = valor financiado + juros incorporados")
                .isEqualByComparingTo(d(dados.get("valor_financiado")).add(jurosIncorporados));
        assertThat(d(t.get("seguro"))).as("totais.seguro").isEqualByComparingTo(seguro);
        assertThat(d(t.get("pagamentos_extras"))).as("totais.pagamentos_extras").isEqualByComparingTo(extras);
        assertThat(d(t.get("tarifas"))).as("totais.tarifas").isEqualByComparingTo(tarifas);
        assertThat(d(t.get("iof"))).as("totais.iof").isEqualByComparingTo(iofTotal);
        assertThat(d(t.get("valor_pago"))).as("totais.valor_pago")
                .isEqualByComparingTo(soma.add(extras).add(tarifasVista).add(iofVista));
    }
}
