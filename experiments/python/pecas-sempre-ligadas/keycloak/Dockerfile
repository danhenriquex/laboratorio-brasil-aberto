# Keycloak em modo de produção otimizado (research R3). Imagem só local, para medir: nunca publicada (ADR 0004).
# Versão conferida no registro oficial em 2026-12-18 (research R1, T001).
FROM quay.io/keycloak/keycloak:26.8.3 AS construcao
ENV KC_DB=postgres \
    KC_HEALTH_ENABLED=true
# O build antecipa a configuração de tempo de construção; a partida com --optimized pula essa etapa.
RUN /opt/keycloak/bin/kc.sh build

FROM quay.io/keycloak/keycloak:26.8.3
COPY --from=construcao /opt/keycloak/ /opt/keycloak/
ENTRYPOINT ["/opt/keycloak/bin/kc.sh"]
CMD ["start", "--optimized", "--import-realm"]
