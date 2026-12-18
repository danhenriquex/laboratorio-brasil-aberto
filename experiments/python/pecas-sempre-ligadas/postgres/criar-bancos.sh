#!/bin/sh
# Bancos separados para o produto e para o Keycloak, cada um com usuário próprio (ADR 0007, decisão 6).
set -eu
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" <<SQL
create user produto with password '${POSTGRES_PASSWORD}';
create database produto owner produto;
create user keycloak with password '${POSTGRES_PASSWORD}';
create database keycloak owner keycloak;
SQL
