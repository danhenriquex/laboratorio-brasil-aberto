package io.github.danhenriquex.brasilaberto.simulador.api;

import io.github.danhenriquex.brasilaberto.simulador.dominio.Cet;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Cronograma.Linha;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Dinheiro;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Percentual;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Premissas;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Simulacao;
import io.github.danhenriquex.brasilaberto.simulador.dominio.TaxaUsada;
import java.math.BigDecimal;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Converte o domínio no JSON do contrato: dinheiro como texto com 2 casas, taxas em percentual com 6 casas, CET
 * anual com 2 casas (R12). A ordem dos campos segue o contrato.
 */
public final class Apresentacao {

    static final DateTimeFormatter INSTANTE = DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss.SSS'Z'").withZone(ZoneOffset.UTC);

    private Apresentacao() {}

    static String instante(Instant instante) {
        return INSTANTE.format(instante);
    }

    private static String d(BigDecimal valor) {
        return valor == null ? null : Dinheiro.formatar(valor);
    }

    static Map<String, Object> resposta(Simulacao.Resultado r) {
        return envelope(simulacao(r.simulacao()), r.meta());
    }

    static Map<String, Object> resposta(Simulacao.Comparacao c) {
        Map<String, Object> dados = new LinkedHashMap<>();
        dados.put("sac", resumo(c.sac()));
        dados.put("price", resumo(c.price()));
        Map<String, Object> diferencas = new LinkedHashMap<>();
        diferencas.put("valor_pago", d(c.price().totais().valorPago().subtract(c.sac().totais().valorPago())));
        diferencas.put("juros", d(c.price().totais().juros().subtract(c.sac().totais().juros())));
        dados.put("diferencas", diferencas);
        return envelope(dados, c.meta());
    }

    private static Map<String, Object> envelope(Object dados, Simulacao.Meta meta) {
        Map<String, Object> corpo = new LinkedHashMap<>();
        corpo.put("dados", dados);
        corpo.put("meta", meta(meta));
        return corpo;
    }

    static Map<String, Object> resumo(Simulacao s) {
        List<Linha> linhas = s.cronograma().linhas();
        Map<String, Object> r = new LinkedHashMap<>();
        r.put("primeira_parcela", d(linhas.getFirst().valor()));
        r.put("ultima_parcela", d(linhas.getLast().valor()));
        r.put("maior_parcela", d(linhas.stream().map(Linha::valor).max(BigDecimal::compareTo).orElseThrow()));
        r.put("valor_pago", d(s.totais().valorPago()));
        r.put("juros", d(s.totais().juros()));
        r.put("cet_anual", s.cet().anual() == null ? null : s.cet().anualPercentual().toPlainString());
        r.put("prazo_final_meses", s.prazoFinalMeses());
        return r;
    }

    public static Map<String, Object> simulacao(Simulacao s) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("sistema", s.sistema().codigo());
        m.put("taxa", taxa(s.taxa()));
        m.put("valor_desejado", d(s.valorDesejado()));
        m.put("valor_financiado", d(s.valorFinanciado()));
        m.put("valor_liberado", d(s.valorLiberado()));
        m.put("iof", iof(s.iof()));
        m.put("tarifas", s.tarifas().stream().map(t -> {
            Map<String, Object> tarifa = new LinkedHashMap<>();
            tarifa.put("nome", t.nome());
            tarifa.put("valor", d(t.valor()));
            tarifa.put("forma_pagamento", t.formaPagamento().codigoTarifa());
            return tarifa;
        }).toList());
        m.put("parcelas", s.cronograma().linhas().stream().map(Apresentacao::parcela).toList());
        m.put("prazo_final_meses", s.prazoFinalMeses());
        m.put("totais", totais(s.totais()));
        m.put("cet", cet(s.cet()));
        m.put("economia_juros", d(s.economiaJuros()));
        return m;
    }

    private static Map<String, Object> taxa(TaxaUsada t) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("forma", t.forma());
        m.put("mensal", Percentual.formatarFracao(t.mensal()));
        m.put("anual", Percentual.formatarFracao(t.anual()));
        m.put("spread", t.spread() == null ? null : Percentual.formatar(t.spread()));
        if (t.referencia() == null) {
            m.put("referencia", null);
        } else {
            TaxaUsada.Referencia r = t.referencia();
            Map<String, Object> ref = new LinkedHashMap<>();
            ref.put("tipo", r.tipo().codigo());
            if (r.modalidade() == null || r.modalidade().tipo() != io.github.danhenriquex.brasilaberto.simulador.dominio.Modalidades.Tipo.MEDIA_MERCADO) {
                ref.put("modalidade", null);
            } else {
                ref.put("modalidade", Map.of("id", r.modalidade().id(), "nome", r.modalidade().nome()));
            }
            ref.put("serie", r.serie());
            ref.put("nome_serie", r.nomeSerie());
            ref.put("valor", Percentual.formatar(r.valor()));
            ref.put("data_referencia", r.dataReferencia().toString());
            m.put("referencia", ref);
        }
        return m;
    }

    private static Map<String, Object> iof(Simulacao.IofCalculado iof) {
        if (iof == null) {
            return null;
        }
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("isento", iof.isento());
        m.put("isencao_declarada", iof.isencaoDeclarada());
        m.put("forma_pagamento", iof.formaPagamento() == null ? null : iof.formaPagamento().codigo());
        m.put("aliquota_diaria", iof.aliquotaDiaria() == null ? null : Percentual.formatar(iof.aliquotaDiaria()));
        m.put("aliquota_adicional", iof.aliquotaAdicional() == null ? null : Percentual.formatar(iof.aliquotaAdicional()));
        m.put("diario", d(iof.diario()));
        m.put("adicional", d(iof.adicional()));
        m.put("total", d(iof.total()));
        m.put("norma", iof.norma());
        if (iof.vigencia() == null) {
            m.put("vigencia", null);
        } else {
            Map<String, Object> vigencia = new LinkedHashMap<>();
            vigencia.put("inicio", iof.vigencia().inicio().toString());
            vigencia.put("fim", iof.vigencia().fim() == null ? null : iof.vigencia().fim().toString());
            m.put("vigencia", vigencia);
        }
        return m;
    }

    private static Map<String, Object> parcela(Linha l) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("numero", l.numero());
        m.put("vencimento", l.vencimento().toString());
        m.put("carencia", l.carencia());
        m.put("juros", d(l.juros()));
        m.put("juros_pagos", d(l.jurosPagos()));
        m.put("amortizacao", d(l.amortizacao()));
        m.put("seguro", d(l.seguro()));
        m.put("valor", d(l.valor()));
        m.put("pagamento_extra", d(l.pagamentoExtra()));
        m.put("saldo", d(l.saldo()));
        return m;
    }

    private static Map<String, Object> totais(Simulacao.Totais t) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("valor_pago", d(t.valorPago()));
        m.put("juros", d(t.juros()));
        m.put("juros_incorporados", d(t.jurosIncorporados()));
        m.put("amortizacao", d(t.amortizacao()));
        m.put("seguro", d(t.seguro()));
        m.put("tarifas", d(t.tarifas()));
        m.put("iof", d(t.iof()));
        m.put("pagamentos_extras", d(t.pagamentosExtras()));
        return m;
    }

    private static Map<String, Object> cet(Cet.Resultado c) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("anual", c.anual() == null ? null : c.anualPercentual().toPlainString());
        m.put("mensal_equivalente", c.mensalEquivalente() == null ? null : Percentual.formatarFracao(c.mensalEquivalente()));
        m.put("motivo", c.motivo());
        m.put("norma", Cet.NORMA);
        return m;
    }

    private static Map<String, Object> meta(Simulacao.Meta meta) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("calculado_em", instante(meta.calculadoEm()));
        m.put("versao_regras", Premissas.VERSAO_REGRAS.toString());
        m.put("premissas", meta.premissas().stream().map(p -> {
            Map<String, Object> premissa = new LinkedHashMap<>();
            premissa.put("id", p.id());
            premissa.put("texto", p.texto());
            return premissa;
        }).toList());
        m.put("aviso", Premissas.AVISO);
        m.put("taxa_referencia", procedencia(meta.taxaReferencia()));
        return m;
    }

    private static Map<String, Object> procedencia(TaxaUsada.Procedencia p) {
        if (p == null) {
            return null;
        }
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("fonte", p.fonte());
        m.put("url_fonte", p.urlFonte());
        m.put("url_documentacao", p.urlDocumentacao());
        m.put("licenca", p.licenca());
        m.put("coletado_em", instante(p.coletadoEm()));
        m.put("desatualizado", p.desatualizado());
        m.put("consultas", p.consultas().stream().map(c -> {
            Map<String, Object> consulta = new LinkedHashMap<>();
            consulta.put("url", c.url());
            consulta.put("coletado_em", instante(c.coletadoEm()));
            consulta.put("desatualizado", c.desatualizado());
            return consulta;
        }).toList());
        return m;
    }
}
