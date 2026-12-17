"""Cópia guardada da compilação vigente: disco, validade, renovação pela versão e consulta única (research R6; FR-011).

- A cópia vale `validade_h` horas a partir da última verificação. Vencida, os metadados dizem o UUID da versão
  vigente: igual ao guardado, nada é baixado (`mesma_versao`); diferente, o texto é baixado, lido e só então troca
  o disco e a memória (`renovada`).
- Uma falha da fonte ou da leitura mantém a cópia anterior, marcada `desatualizado`, e espera `_ESPERA_S` antes de
  tentar de novo. Sem cópia, a falha vira o erro de domínio com "Não encontrei…".
- Pedidos simultâneos aguardam a mesma renovação (consulta única, como o cache do E3).
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

from normas_transito import registro, textos
from normas_transito.config import Configuracao
from normas_transito.erros import ERROS_DE_FONTE, ErroDominio
from normas_transito.leitura import Compilacao, ler_compilacao

_ESPERA_S = 300.0
_NOME = "ctb-compilacao"


def instante(momento: datetime) -> str:
    momento = momento.astimezone(UTC)
    return momento.strftime("%Y-%m-%dT%H:%M:%S.") + f"{momento.microsecond // 1000:03d}Z"


@dataclass(frozen=True)
class InfoCopia:
    url: str
    uuid: str
    coletado_em: datetime
    verificado_em: datetime
    sha256: str
    tamanho: int
    url_metadados: str
    url_norma: str
    urn: str

    def para_json(self) -> dict:
        return {
            **self.__dict__,
            "coletado_em": instante(self.coletado_em),
            "verificado_em": instante(self.verificado_em),
        }

    @classmethod
    def de_json(cls, dados: dict) -> InfoCopia:
        return cls(
            **{
                **dados,
                "coletado_em": datetime.fromisoformat(dados["coletado_em"]),
                "verificado_em": datetime.fromisoformat(dados["verificado_em"]),
            }
        )


@dataclass(frozen=True)
class Estado:
    compilacao: Compilacao
    info: InfoCopia
    desatualizado: bool
    resultado: str


class CopiaGuardada:
    def __init__(self, config: Configuracao, cliente, relogio, metricas=None) -> None:
        self._config = config
        self._cliente = cliente
        self._relogio = relogio
        self._metricas = metricas
        self._pasta = Path(config.dir_dados) / "copias"
        self._validade = timedelta(hours=config.validade_h)
        self._atual: tuple[Compilacao, InfoCopia] | None = None
        self._carregada = False
        self._desatualizado = False
        self._proxima_tentativa: float | None = None
        self._tarefa: asyncio.Task | None = None
        self.ultimo_erro: str | None = None

    # --- disco ----------------------------------------------------------------------------------------------
    @property
    def _html(self) -> Path:
        return self._pasta / f"{_NOME}.html"

    @property
    def _json(self) -> Path:
        return self._pasta / f"{_NOME}.json"

    def _ler_do_disco(self) -> tuple[Compilacao, InfoCopia] | None:
        if not (self._html.exists() and self._json.exists()):
            return None
        try:
            info = InfoCopia.de_json(json.loads(self._json.read_text(encoding="utf-8")))
            conteudo = self._html.read_bytes()
            if hashlib.sha256(conteudo).hexdigest() != info.sha256:
                raise ValueError("sha256 da cópia em disco não confere")
            return ler_compilacao(conteudo, self._config.minimo_artigos), info
        except (ValueError, KeyError, TypeError, ErroDominio) as erro:
            registro.registrar_evento("copia_em_disco_ignorada", {"motivo": str(erro)})
            return None

    def _gravar(self, arquivo: Path, conteudo: bytes) -> None:
        self._pasta.mkdir(parents=True, exist_ok=True)
        temporario = arquivo.with_suffix(arquivo.suffix + ".tmp")
        temporario.write_bytes(conteudo)
        os.replace(temporario, arquivo)

    def _gravar_info(self, info: InfoCopia) -> None:
        self._gravar(self._json, json.dumps(info.para_json(), ensure_ascii=False, indent=2).encode("utf-8"))

    async def _carregar(self) -> None:
        if not self._carregada:
            self._carregada = True
            lida = await asyncio.to_thread(self._ler_do_disco)
            if lida and self._atual is None:
                self._usar(*lida)

    def _usar(self, compilacao: Compilacao, info: InfoCopia) -> None:
        self._atual = (compilacao, info)
        if self._metricas:
            self._metricas.definir_anotacoes(compilacao.contagem)

    # --- renovação ------------------------------------------------------------------------------------------
    async def _renovar(self) -> str:
        versao = await self._cliente.versao_vigente()
        agora = self._relogio.agora()
        if self._atual is not None and self._atual[1].uuid == versao.uuid:
            compilacao, info = self._atual
            info = replace(info, verificado_em=agora, url_metadados=versao.url_metadados, url_norma=versao.url_norma)
            await asyncio.to_thread(self._gravar_info, info)
            self._atual = (compilacao, info)
            return "mesma_versao"

        conteudo = await self._cliente.baixar(versao.url_texto)
        compilacao = await asyncio.to_thread(ler_compilacao, conteudo, self._config.minimo_artigos)
        info = InfoCopia(
            url=versao.url_texto,
            uuid=versao.uuid,
            coletado_em=agora,
            verificado_em=agora,
            sha256=hashlib.sha256(conteudo).hexdigest(),
            tamanho=len(conteudo),
            url_metadados=versao.url_metadados,
            url_norma=versao.url_norma,
            urn=versao.urn,
        )
        await asyncio.to_thread(self._gravar, self._html, conteudo)
        await asyncio.to_thread(self._gravar_info, info)
        self._usar(compilacao, info)
        return "renovada"

    async def _renovar_unico(self) -> str:
        """Consulta única: quem chega durante uma renovação aguarda a mesma."""
        if self._tarefa is None:
            self._tarefa = asyncio.ensure_future(self._renovar())
            self._tarefa.add_done_callback(lambda _: setattr(self, "_tarefa", None))
        resultado = await asyncio.shield(self._tarefa)
        self._desatualizado = False
        self._proxima_tentativa = None
        self.ultimo_erro = None
        return resultado

    def _falhou(self, erro: ErroDominio) -> None:
        """Sem cópia, a falha sobe com "Não encontrei…"; com cópia, ela fica marcada como desatualizada."""
        registro.registrar_evento("renovacao_falhou", {"tipo": erro.tipo})
        self.ultimo_erro = erro.detalhe
        if self._atual is None:
            raise type(erro)(textos.NAO_ENCONTREI_FONTE.format(motivo=erro.detalhe)) from erro
        self._desatualizado = True
        self._proxima_tentativa = self._relogio.monotonic() + _ESPERA_S

    def _estado(self, resultado: str) -> Estado:
        if self._metricas:
            self._metricas.registrar_copia(resultado)
        compilacao, info = self._atual
        return Estado(compilacao, info, self._desatualizado, resultado)

    async def obter(self) -> Estado:
        await self._carregar()
        if self._atual is not None:
            verificado_em = self._atual[1].verificado_em
            if not self._desatualizado and self._relogio.agora() - verificado_em < self._validade:
                return self._estado("acerto")
            if self._proxima_tentativa is not None and self._relogio.monotonic() < self._proxima_tentativa:
                return self._estado("desatualizado")
        try:
            resultado = await self._renovar_unico()
        except ERROS_DE_FONTE as erro:
            self._falhou(erro)
            return self._estado("desatualizado")
        return self._estado(resultado)

    async def atualizar(self) -> str:
        """Renovação forçada (POST /v1/operacao/atualizar): ignora a validade e a espera entre tentativas."""
        await self._carregar()
        try:
            resultado = await self._renovar_unico()
        except ERROS_DE_FONTE as erro:
            self._falhou(erro)
            self._estado("desatualizado")
            return "falhou_mantida_anterior"
        self._estado(resultado)
        return resultado

    def estado_atual(self) -> Estado | None:
        if self._atual is None:
            return None
        compilacao, info = self._atual
        return Estado(compilacao, info, self._desatualizado, "acerto")
