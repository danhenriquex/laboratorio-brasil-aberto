package io.github.danhenriquex.brasilaberto.simulador.api;

import io.github.danhenriquex.brasilaberto.simulador.dominio.AliquotasIof;
import io.github.danhenriquex.brasilaberto.simulador.dominio.Percentual;
import java.time.LocalDate;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

/** Catálogos fixos, conferidos em 2026-12-13. Não consultam nada. */
@RestController
public class CatalogosController {

    @GetMapping("/v1/iof/aliquotas")
    public Map<String, Object> aliquotas() {
        List<Map<String, Object>> dados = AliquotasIof.PERIODOS.stream().map(p -> {
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("tomador", p.tomador().codigo());
            m.put("inicio", p.inicio().toString());
            m.put("fim", p.fim() == null ? null : p.fim().toString());
            m.put("oferecido", p.oferecido());
            m.put("diaria", p.diaria() == null ? null : Percentual.formatar(p.diaria()));
            m.put("adicional", p.adicional() == null ? null : Percentual.formatar(p.adicional()));
            m.put("teto_dias", p.oferecido() ? AliquotasIof.TETO_DIAS : null);
            m.put("norma", p.norma());
            m.put("verificacao", p.verificacao());
            m.put("motivo", p.motivo());
            return m;
        }).toList();
        return catalogo(dados, AliquotasIof.VERIFICADO_EM, AliquotasIof.FONTES);
    }

    static Map<String, Object> catalogo(Object dados, LocalDate verificadoEm, List<String> fontes) {
        Map<String, Object> meta = new LinkedHashMap<>();
        meta.put("verificado_em", verificadoEm.toString());
        meta.put("fontes", fontes);
        Map<String, Object> corpo = new LinkedHashMap<>();
        corpo.put("dados", dados);
        corpo.put("meta", meta);
        return corpo;
    }
}
