package io.github.danhenriquex.brasilaberto.simulador.apoio;

import static org.assertj.core.api.Assertions.assertThat;

import com.networknt.schema.Schema;
import com.networknt.schema.SchemaLocation;
import com.networknt.schema.SchemaRegistry;
import com.networknt.schema.SpecificationVersion;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.dataformat.yaml.YAMLMapper;

/**
 * Valida corpos JSON contra os schemas de {@code components.schemas} de um openapi.yaml (R15), com o
 * json-schema-validator no Draft 2020-12 (o dialeto do OpenAPI 3.1). {@link #E5} é o contrato deste serviço;
 * {@link #E2}, o do serviço de séries, usado para conferir as respostas simuladas do E2.
 */
public final class Contrato {

    public static final Contrato E5 = new Contrato("simulador-credito", Repositorio.CONTRATO.resolve("openapi.yaml"));
    public static final Contrato E2 = new Contrato("series-bcb", Repositorio.RAIZ.resolve("contracts/series-bcb/openapi.yaml"));

    private final String id;
    private final SchemaRegistry registro;
    private final Map<String, Schema> schemas = new ConcurrentHashMap<>();

    private Contrato(String nome, Path arquivo) {
        id = "https://contrato.brasil-aberto.local/" + nome + "/openapi.json";
        JsonNode documento = YAMLMapper.builder().build().readTree(Repositorio.texto(arquivo));
        String json = JsonMapper.builder().build().writeValueAsString(documento);
        registro = SchemaRegistry.withDefaultDialect(SpecificationVersion.DRAFT_2020_12, b -> b.schemas(Map.of(id, json)));
    }

    public List<String> errosEm(String schema, JsonNode corpo) {
        Schema s = schemas.computeIfAbsent(schema, nome -> registro.getSchema(SchemaLocation.of(id + "#/components/schemas/" + nome)));
        return s.validate(corpo).stream().map(e -> e.getInstanceLocation() + ": " + e.getMessage()).toList();
    }

    public void conferir(String schema, JsonNode corpo) {
        assertThat(errosEm(schema, corpo)).as("corpo fora do contrato (%s): %s", schema, corpo).isEmpty();
    }

    /** Atalhos para o contrato do E5. */
    public static List<String> erros(String schema, JsonNode corpo) {
        return E5.errosEm(schema, corpo);
    }

    public static void validar(String schema, JsonNode corpo) {
        E5.conferir(schema, corpo);
    }
}
