package io.github.danhenriquex.brasilaberto.simulador.apoio;

import static org.assertj.core.api.Assertions.assertThat;

import com.networknt.schema.Schema;
import com.networknt.schema.SchemaLocation;
import com.networknt.schema.SchemaRegistry;
import com.networknt.schema.SpecificationVersion;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.dataformat.yaml.YAMLMapper;

/**
 * Valida corpos JSON contra os schemas de {@code components.schemas} do openapi.yaml do E5 (R15), com o
 * json-schema-validator no Draft 2020-12 (o dialeto do OpenAPI 3.1).
 */
public final class Contrato {

    private static final String ID = "https://contrato.brasil-aberto.local/simulador-credito/openapi.json";
    private static final SchemaRegistry REGISTRO;
    private static final Map<String, Schema> SCHEMAS = new ConcurrentHashMap<>();

    static {
        JsonNode documento = YAMLMapper.builder().build().readTree(Repositorio.texto(Repositorio.CONTRATO.resolve("openapi.yaml")));
        String json = JsonMapper.builder().build().writeValueAsString(documento);
        REGISTRO = SchemaRegistry.withDefaultDialect(SpecificationVersion.DRAFT_2020_12, b -> b.schemas(Map.of(ID, json)));
    }

    private Contrato() {}

    public static List<String> erros(String schema, JsonNode corpo) {
        Schema s = SCHEMAS.computeIfAbsent(schema, nome -> REGISTRO.getSchema(SchemaLocation.of(ID + "#/components/schemas/" + nome)));
        return s.validate(corpo).stream().map(e -> e.getInstanceLocation() + ": " + e.getMessage()).toList();
    }

    public static void validar(String schema, JsonNode corpo) {
        assertThat(erros(schema, corpo)).as("corpo fora do contrato (%s): %s", schema, corpo).isEmpty();
    }
}
