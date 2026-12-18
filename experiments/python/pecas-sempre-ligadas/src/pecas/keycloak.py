"""Cliente mínimo do Keycloak para a medição: contas de teste, login, renovação, JWKS e papéis do token.

O login é por senha no client `medicao`, que só existe para a medição (research R5). As senhas vêm do `.env` e não
aparecem em nenhuma saída (Constituição IX). Os papéis são lidos do payload sem validar a assinatura: aqui o token
acabou de vir do próprio Keycloak; validar é o trabalho do backend do produto (ADR 0007).
"""

from __future__ import annotations

import base64
import json
import os
from dataclasses import dataclass
from pathlib import Path

import httpx

BASE_URL = "http://127.0.0.1:8080"
PRONTIDAO_URL = "http://127.0.0.1:9000/health/ready"
REALM = "produto"
CLIENT_MEDICAO = "medicao"
CONTAS = {"usuario": ("usuario-teste", "CONTA_USUARIO_SENHA"), "admin": ("admin-teste", "CONTA_ADMIN_SENHA")}
RAIZ = Path(__file__).resolve().parents[2]


def carregar_env(caminho: Path = RAIZ / ".env") -> None:
    """Põe as variáveis do `.env` do experimento no ambiente, sem sobrescrever as que já existem."""
    if not caminho.exists():
        return
    for linha in caminho.read_text().splitlines():
        linha = linha.strip()
        if linha and not linha.startswith("#") and "=" in linha:
            chave, valor = linha.split("=", 1)
            os.environ.setdefault(chave.strip(), valor.strip())


def papeis_do_token(token: str) -> set[str]:
    partes = token.split(".")
    if len(partes) != 3:
        raise ValueError("token não tem três partes")
    payload = partes[1] + "=" * (-len(partes[1]) % 4)
    dados = json.loads(base64.urlsafe_b64decode(payload))
    return set(dados.get("realm_access", {}).get("roles", []))


@dataclass
class Tokens:
    acesso: str
    renovacao: str


class Keycloak:
    def __init__(self, base_url: str = BASE_URL, tempo_limite: float = 10.0) -> None:
        self._http = httpx.Client(base_url=base_url, timeout=tempo_limite)

    def fechar(self) -> None:
        self._http.close()

    def _token_admin(self) -> str:
        resposta = self._http.post(
            "/realms/master/protocol/openid-connect/token",
            data={"grant_type": "password", "client_id": "admin-cli", "username": "admin",
                  "password": os.environ["KEYCLOAK_ADMIN_SENHA"]},
        )
        resposta.raise_for_status()
        return resposta.json()["access_token"]

    def preparar_contas(self) -> None:
        """Cria (ou reaproveita) as contas `usuario-teste` e `admin-teste`, com senha do `.env`; a admin ganha o papel `admin`."""
        cabecalho = {"Authorization": f"Bearer {self._token_admin()}"}
        admin_url = f"/admin/realms/{REALM}"
        for papel, (nome, variavel) in CONTAS.items():
            corpo = {
                "username": nome, "enabled": True, "emailVerified": True,
                "firstName": "Conta", "lastName": "de teste", "email": f"{nome}@exemplo.invalid",
                "requiredActions": [],
            }
            criacao = self._http.post(f"{admin_url}/users", json=corpo, headers=cabecalho)
            if criacao.status_code not in (201, 409):
                criacao.raise_for_status()
            usuario_id = self._http.get(
                f"{admin_url}/users", params={"username": nome, "exact": "true"}, headers=cabecalho
            ).json()[0]["id"]
            self._http.put(
                f"{admin_url}/users/{usuario_id}/reset-password",
                json={"type": "password", "value": os.environ[variavel], "temporary": False}, headers=cabecalho,
            ).raise_for_status()
            if papel == "admin":
                papel_admin = self._http.get(f"{admin_url}/roles/admin", headers=cabecalho).json()
                self._http.post(
                    f"{admin_url}/users/{usuario_id}/role-mappings/realm", json=[papel_admin], headers=cabecalho
                ).raise_for_status()

    def login(self, papel: str = "usuario") -> Tokens:
        nome, variavel = CONTAS[papel]
        resposta = self._http.post(
            f"/realms/{REALM}/protocol/openid-connect/token",
            data={"grant_type": "password", "client_id": CLIENT_MEDICAO, "username": nome,
                  "password": os.environ[variavel], "scope": "openid"},
        )
        resposta.raise_for_status()
        dados = resposta.json()
        return Tokens(dados["access_token"], dados["refresh_token"])

    def renovar(self, tokens: Tokens) -> Tokens:
        resposta = self._http.post(
            f"/realms/{REALM}/protocol/openid-connect/token",
            data={"grant_type": "refresh_token", "client_id": CLIENT_MEDICAO, "refresh_token": tokens.renovacao},
        )
        resposta.raise_for_status()
        dados = resposta.json()
        return Tokens(dados["access_token"], dados["refresh_token"])

    def jwks(self) -> dict:
        resposta = self._http.get(f"/realms/{REALM}/protocol/openid-connect/certs")
        resposta.raise_for_status()
        return resposta.json()


def pronto(tempo_limite: float = 2.0) -> bool:
    try:
        return httpx.get(PRONTIDAO_URL, timeout=tempo_limite).status_code == 200
    except httpx.HTTPError:
        return False
