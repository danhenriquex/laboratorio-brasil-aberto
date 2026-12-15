"""Cargas em segundo plano: uma por vez, reconstruindo a base inteira e trocando-a só no fim (research.md R5, R6).

Estados: na_fila → baixando → transformando → verificando → concluida | inalterada | falhou. O trabalho pesado
(extração, transformação, verificações) roda em `asyncio.to_thread`. Uma falha em qualquer passo deixa a base atual
intocada. As cargas vivem na memória do processo: a em curso e as últimas 20 terminadas.
"""

from __future__ import annotations

import asyncio
import hashlib
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from indicadores_cvm import registro, transformacao
from indicadores_cvm.base import GerenciadorBase, pasta_das_bases
from indicadores_cvm.config import Configuracao
from indicadores_cvm.erros import AnoNaoPublicado, CargaEmAndamento, ErroDeFonte, NaoEncontrado
from indicadores_cvm.fonte_cvm import INDICE, Arquivo, FonteCVM
from indicadores_cvm.metricas import SemMetricas
from indicadores_cvm.respostas import instante
from indicadores_cvm.transformacao.verificacoes import erros, verificar

HISTORICO = 20
ETAPAS = ("download_s", "extracao_s", "transformacao_s", "verificacao_s")
TERMINADOS = ("concluida", "inalterada", "falhou")


def resumo_interno(erro: BaseException, linhas: int = 15, limite: int = 2000) -> str:
    """O erro para o registro do serviço, não para a resposta (FR-026).

    Ficam fora as linhas com `;`: são linhas cruas dos CSVs (um erro de leitura do DuckDB repete a linha original), e
    uma linha do cadastro pode trazer as colunas de pessoa (R11).
    """
    texto = f"{type(erro).__name__}: {erro}"
    mantidas = [linha for linha in texto.splitlines() if ";" not in linha]
    return "\n".join(mantidas[-linhas:])[-limite:]


class _Falha(Exception):
    def __init__(self, tipo: str, detalhe: str) -> None:
        super().__init__(detalhe)
        self.tipo = tipo
        self.detalhe = detalhe


@dataclass
class Carga:
    id: str
    anos: list[int]
    transformacao: str
    criada_em: datetime
    correlacao_id: str | None = None
    estado: str = "na_fila"
    etapas: dict[str, float | None] = field(default_factory=lambda: dict.fromkeys(ETAPAS))
    por_ano: dict[int, dict] = field(default_factory=dict)
    verificacoes: list[transformacao.Verificacao] = field(default_factory=list)
    erro: dict[str, str] | None = None
    terminada_em: datetime | None = None
    erro_interno: str | None = None  # só para o registro, nunca na resposta

    def __post_init__(self) -> None:
        for ano in self.anos:
            self.por_ano.setdefault(ano, {"resultado": "pendente", "sha256": None, "data_arquivo": None})

    @property
    def terminada(self) -> bool:
        return self.estado in TERMINADOS

    def para_dict(self) -> dict:
        return {
            "id": self.id,
            "anos": self.anos,
            "estado": self.estado,
            "transformacao": self.transformacao,
            "etapas": dict(self.etapas),
            "por_ano": {
                str(ano): {
                    "resultado": p["resultado"],
                    "sha256": p["sha256"],
                    "data_arquivo": instante(p["data_arquivo"]) if p["data_arquivo"] else None,
                }
                for ano, p in sorted(self.por_ano.items())
            },
            "verificacoes": [{"teste": v.teste, "severidade": v.severidade, "falhas": v.falhas} for v in self.verificacoes],
            "erro": self.erro,
            "criada_em": instante(self.criada_em),
            "terminada_em": instante(self.terminada_em) if self.terminada_em else None,
        }


def _sha256(caminho: Path) -> str:
    resumo = hashlib.sha256()
    with caminho.open("rb") as arquivo:
        for pedaco in iter(lambda: arquivo.read(1 << 20), b""):
            resumo.update(pedaco)
    return resumo.hexdigest()


class GerenciadorCargas:
    def __init__(self, config: Configuracao, relogio, bases: GerenciadorBase, *, fonte: FonteCVM | None = None,
                 transformar=None, metricas=None) -> None:
        self._config = config
        self._metricas = metricas or SemMetricas()
        self._relogio = relogio
        self._bases = bases
        self._fonte = fonte or FonteCVM(config, relogio)
        self._transformar = transformar or transformacao.transformar
        self._cargas: OrderedDict[str, Carga] = OrderedDict()
        self._tarefas: dict[str, asyncio.Task] = {}
        self._em_curso: Carga | None = None
        self._ultima: Carga | None = None

    # --- consulta ---

    def em_curso(self) -> Carga | None:
        return self._em_curso

    def ultima(self) -> Carga | None:
        return self._ultima

    def obter(self, id_carga: str) -> Carga:
        carga = self._cargas.get(id_carga)
        if carga is None:
            raise NaoEncontrado(f"a carga {id_carga} não existe (as cargas vivem na memória do processo)")
        return carga

    async def aguardar(self, id_carga: str) -> Carga:
        tarefa = self._tarefas.get(id_carga)
        if tarefa is not None:
            await asyncio.shield(tarefa)
        return self.obter(id_carga)

    # --- criação ---

    async def criar(self, anos: list[int], correlacao_id: str | None = None) -> tuple[Carga, bool]:
        """Uma carga por vez: os mesmos anos devolvem a carga em curso; outros anos, `CargaEmAndamento`."""
        anos = sorted(anos)
        if self._em_curso is not None:
            if self._em_curso.anos == anos:
                return self._em_curso, False
            raise CargaEmAndamento(self._em_curso.id)
        carga = Carga(str(uuid.uuid4()), anos, self._config.transformacao, self._relogio.agora(), correlacao_id)
        self._em_curso = carga
        self._cargas[carga.id] = carga
        self._tarefas[carga.id] = asyncio.create_task(self._executar(carga))
        return carga, True

    async def parar(self) -> None:
        for tarefa in self._tarefas.values():
            tarefa.cancel()
        await asyncio.gather(*self._tarefas.values(), return_exceptions=True)

    # --- execução ---

    def _medir(self, carga: Carga, etapa: str, inicio: float) -> None:
        carga.etapas[etapa] = round(float(self._relogio.monotonic() - inicio), 3)

    async def _executar(self, carga: Carga) -> None:
        destino = pasta_das_bases(self._config.dados) / f"base-{carga.id}.duckdb"
        try:
            await self._etapas(carga, destino)
        except ErroDeFonte as erro:
            self._falhar(carga, erro.tipo, erro.detalhe)
        except _Falha as falha:
            self._falhar(carga, falha.tipo, falha.detalhe)
        except Exception as erro:  # noqa: BLE001 - falha não prevista vira erro-interno, sem derrubar o serviço
            carga.erro_interno = resumo_interno(erro)
            self._falhar(carga, "erro-interno", "erro interno na carga; a base anterior continua, e o registro do serviço tem os detalhes")
        finally:
            if carga.estado == "falhou":
                destino.unlink(missing_ok=True)
                destino.with_name(destino.name + ".wal").unlink(missing_ok=True)
            self._terminar(carga)

    def _falhar(self, carga: Carga, tipo: str, detalhe: str) -> None:
        carga.estado = "falhou"
        carga.erro = {"tipo": tipo, "detalhe": detalhe}

    def _terminar(self, carga: Carga) -> None:
        carga.terminada_em = self._relogio.agora()
        self._em_curso = None
        self._ultima = carga
        self._tarefas.pop(carga.id, None)
        self._metricas.registrar_carga(carga)
        while len(self._cargas) > HISTORICO:
            self._cargas.popitem(last=False)
        registro.registrar_carga(
            carga_id=carga.id,
            correlacao_id=carga.correlacao_id,
            anos=carga.anos,
            estado=carga.estado,
            transformacao=carga.transformacao,
            etapas=dict(carga.etapas),
            violacoes=[v.teste for v in carga.verificacoes if v.falhas > 0],
            erro=(carga.erro or {}).get("tipo"),
            erro_interno=carga.erro_interno,
        )

    async def _etapas(self, carga: Carga, destino: Path) -> None:
        # 1. download dos anos pedidos
        carga.estado = "baixando"
        inicio = self._relogio.monotonic()
        with self._bases.usar() as base:
            atuais = {a["ano"]: a for a in base.arquivos(base.anos_carregados())} if base is not None else {}
        baixados: dict[int, Arquivo] = {}
        for ano in carga.anos:
            try:
                anterior = self._arquivo_da_base(atuais[ano]) if ano in atuais else None
                arquivo = await self._fonte.baixar_ano(ano, anterior)
            except AnoNaoPublicado:
                carga.por_ano[ano]["resultado"] = "nao_publicado"
                continue
            except ErroDeFonte:
                carga.por_ano[ano]["resultado"] = "falhou"
                raise
            baixados[ano] = arquivo
            igual = atuais.get(ano, {}).get("sha256") == arquivo.sha256
            carga.por_ano[ano] = {
                "resultado": "inalterado" if igual else "atualizado",
                "sha256": arquivo.sha256,
                "data_arquivo": arquivo.data_arquivo or arquivo.coletado_em,
            }
        if not any(p["resultado"] == "atualizado" for p in carga.por_ano.values()):
            self._medir(carga, "download_s", inicio)
            carga.estado = "inalterada"
            return
        cadastro = await self._fonte.baixar_cadastro()
        self._medir(carga, "download_s", inicio)

        # 2. extração: os anos já carregados mais os novos (a base é reconstruída inteira)
        inicio = self._relogio.monotonic()
        arquivos = {ano: self._arquivo_da_base(linha) for ano, linha in atuais.items()}
        arquivos.update(baixados)
        novos = {ano for ano in baixados if carga.por_ano[ano]["resultado"] == "atualizado"}
        brutos = await asyncio.to_thread(self._extrair, arquivos, novos)
        self._medir(carga, "extracao_s", inicio)

        # 3. transformação
        carga.estado = "transformando"
        inicio = self._relogio.monotonic()
        destino.parent.mkdir(parents=True, exist_ok=True)
        try:
            await asyncio.to_thread(self._transformar, carga.transformacao, brutos, cadastro.caminho, destino)
            await asyncio.to_thread(transformacao.gravar_arquivos, destino, brutos, arquivos)
        except Exception as erro:
            carga.erro_interno = resumo_interno(erro)
            anos = ", ".join(str(ano) for ano in sorted(brutos))
            raise _Falha(
                "transformacao-falhou",
                f"a transformação ({carga.transformacao}) dos anos {anos} não terminou, provavelmente por um dado que ela "
                "não sabe ler; a base anterior continua, e o registro do serviço tem os detalhes",
            ) from erro
        self._medir(carga, "transformacao_s", inicio)

        # 4. verificações nos dados
        carga.estado = "verificando"
        inicio = self._relogio.monotonic()
        carga.verificacoes = await asyncio.to_thread(verificar, destino, carga.transformacao)
        self._medir(carga, "verificacao_s", inicio)
        com_erro = erros(carga.verificacoes)
        if com_erro:
            lista = ", ".join(f"{v.teste} ({v.falhas})" for v in com_erro)
            raise _Falha("verificacao-falhou", f"verificações com erro: {lista}; a base anterior continua")

        # 5. troca
        transformacao.gravar_construcao(destino, carga.transformacao, self._relogio.agora())
        self._bases.trocar(destino)
        carga.estado = "concluida"

    def _arquivo_da_base(self, linha: dict) -> Arquivo:
        ano = linha["ano"]
        return Arquivo(
            ano=ano,
            url=linha["url"],
            caminho=self._fonte.pasta_arquivos / f"dfp_cia_aberta_{ano}.zip",
            sha256=linha["sha256"],
            etag=linha["etag"],
            data_arquivo=linha["data_arquivo"],
            coletado_em=linha["coletado_em"],
        )

    def _extrair(self, arquivos: dict[int, Arquivo], novos: set[int]) -> dict[int, Path]:
        brutos = {}
        for ano, arquivo in sorted(arquivos.items()):
            pasta = self._config.dados / "brutos" / str(ano) / arquivo.sha256
            if ano not in novos and (pasta / INDICE.format(ano=ano)).exists():
                brutos[ano] = pasta
                continue
            if not arquivo.caminho.exists() or _sha256(arquivo.caminho) != arquivo.sha256:
                raise _Falha("erro-interno", f"o arquivo de {ano} da base atual não está mais no disco; carregue {ano} de novo")
            brutos[ano] = self._fonte.extrair(arquivo.caminho, ano, arquivo.sha256)
        return brutos
