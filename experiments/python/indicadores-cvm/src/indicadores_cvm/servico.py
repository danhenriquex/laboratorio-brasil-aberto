"""Casos de uso, sem FastAPI: valida as entradas, consulta a base e monta as respostas (FR-025)."""

from __future__ import annotations

import re

from indicadores_cvm import catalogo, entradas, respostas
from indicadores_cvm.base import GerenciadorBase
from indicadores_cvm.cargas import GerenciadorCargas
from indicadores_cvm.cliente_e2 import ClienteE2
from indicadores_cvm.config import Configuracao
from indicadores_cvm.erros import AnoNaoCarregado, EntradaInvalida, NaoEncontrado

_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


class Servico:
    def __init__(
        self, bases: GerenciadorBase, config: Configuracao, relogio, cargas: GerenciadorCargas | None = None,
        e2: ClienteE2 | None = None,
    ) -> None:
        self._bases = bases
        self._config = config
        self._relogio = relogio
        self._cargas = cargas or GerenciadorCargas(config, relogio, bases)
        self._e2 = e2 or ClienteE2(config, relogio)

    @property
    def cargas(self) -> GerenciadorCargas:
        return self._cargas

    def anos_carregados(self) -> int:
        with self._bases.usar() as base:
            return 0 if base is None else len(base.anos_carregados())

    def base_carregada(self) -> bool:
        with self._bases.usar() as base:
            return base is not None and bool(base.anos_carregados())

    # --- US4 ---

    def buscar_empresas(self, busca: str | None, cnpj: str | None, pagina: str | None, itens: str | None) -> dict:
        pedido = entradas.busca_empresas(busca, cnpj, pagina, itens)
        with self._bases.usar() as base:
            carregados = self._anos_ou_erro(base)
            total, empresas = base.buscar_empresas(
                pedido.busca, pedido.cnpj, pedido.itens, (pedido.pagina - 1) * pedido.itens
            )
            meta = respostas.meta(base.arquivos(carregados))
        return {
            "dados": empresas,
            "meta": meta,
            "paginacao": {
                "pagina": pedido.pagina, "itens": pedido.itens, "total": total,
                "paginas": -(-total // pedido.itens),
            },
        }

    def empresa(self, codigo: str) -> dict:
        codigo_cvm = entradas.codigo_cvm(codigo)
        with self._bases.usar() as base:
            self._anos_ou_erro(base)
            empresa = base.empresa(codigo_cvm)
            if empresa is None:
                raise NaoEncontrado(f"a empresa {codigo_cvm} não tem documento na base")
            meta = respostas.meta(base.arquivos(empresa["anos"]))
        return {"dados": empresa, "meta": meta}

    @staticmethod
    def _anos_ou_erro(base) -> list[int]:
        carregados = base.anos_carregados() if base is not None else []
        if not carregados:
            raise AnoNaoCarregado([])
        return carregados

    # --- US2 ---

    async def criar_carga(self, corpo: object, correlacao_id: str | None = None) -> tuple[dict, bool]:
        if not isinstance(corpo, dict) or set(corpo) - {"anos"}:
            raise EntradaInvalida("corpo", "o corpo precisa ser um objeto JSON só com o campo anos")
        if "anos" not in corpo:
            raise EntradaInvalida("anos", "o campo anos é obrigatório")
        anos = entradas.anos_da_carga(corpo["anos"], ano_corrente=self._relogio.hoje_sp().year)
        carga, criada = await self._cargas.criar(anos, correlacao_id)
        return {"dados": carga.para_dict()}, criada

    def carga(self, id_carga: str) -> dict:
        if not _UUID.fullmatch(id_carga):
            raise EntradaInvalida("id", f"precisa ser um UUID, recebi {id_carga!r}")
        return {"dados": self._cargas.obter(id_carga).para_dict()}

    def estado_base(self) -> dict:
        hoje = self._relogio.hoje_sp()
        em_curso, ultima = self._cargas.em_curso(), self._cargas.ultima()
        estado = {
            "anos": [], "transformacao": None, "carregada_em": None, "verificacoes": [],
            "carga_em_curso": em_curso.para_dict() if em_curso else None,
            "ultima_carga": ultima.para_dict() if ultima else None,
        }
        with self._bases.usar() as base:
            if base is None:
                return {"dados": estado}
            construcao = base.construcao() or {}
            estado["transformacao"] = construcao.get("transformacao")
            carregada = construcao.get("carregada_em")
            estado["carregada_em"] = respostas.instante(carregada) if carregada else None
            estado["verificacoes"] = base.verificacoes()
            estado["anos"] = [
                {
                    "ano": a["ano"],
                    "url": a["url"],
                    "sha256": a["sha256"],
                    "data_arquivo": respostas.instante(a["data_arquivo"] or a["coletado_em"]),
                    "coletado_em": respostas.instante(a["coletado_em"]),
                    "empresas": a["empresas"],
                    "documentos": a["documentos"],
                    "possivelmente_incompleto": respostas.possivelmente_incompleto(a["ano"], hoje),
                }
                for a in base.arquivos(base.anos_carregados())
            ]
        return {"dados": estado}

    def catalogo(self) -> dict:
        return {"dados": catalogo.como_documento()}

    async def indicadores(
        self, codigo: str, inicio: str | None, fim: str | None, comparar: str | None = None,
        correlacao_id: str | None = None,
    ) -> dict:
        # tudo validado antes de abrir a base
        codigo_cvm = entradas.codigo_cvm(codigo)
        pedir_comparacao = entradas.comparar(comparar)
        hoje = self._relogio.hoje_sp()
        entradas.intervalo(inicio, fim, ano_corrente=hoje.year, ultimo_carregado=None, maximo=self._config.intervalo_max_anos)

        with self._bases.usar() as base:
            corpo, crescimentos = self._indicadores(base, codigo_cvm, inicio, fim, hoje)
        if pedir_comparacao:
            await self._comparar(corpo["dados"]["anos"], crescimentos, correlacao_id)
        return corpo

    async def _comparar(self, anos: list[dict], crescimentos: dict[int, tuple], correlacao_id: str | None) -> None:
        """Acrescenta a Selic, o IPCA e o crescimento real a cada ano entregue (FR-014–FR-016)."""
        entregues = [item["ano"] for item in anos if item["situacao"] == "entregue"]
        resultado = await self._e2.series_do_intervalo(min(entregues), max(entregues), correlacao_id) if entregues else None
        for item in anos:
            if item["situacao"] != "entregue":
                item["motivo_comparacao"] = "ano-sem-resultado"
                continue
            motivo = resultado.motivo_do_ano(item["ano"])
            if motivo is not None:
                item["motivo_comparacao"] = motivo
                continue
            receita, lucro = crescimentos[item["ano"]]
            item["comparacao"] = respostas.comparacao(resultado.anos[item["ano"]], receita, lucro, resultado.meta)
            item["motivo_comparacao"] = None

    def _indicadores(self, base, codigo_cvm: str, inicio: str | None, fim: str | None, hoje) -> tuple[dict, dict]:
        """A resposta sem a comparação, e os crescimentos nominais sem arredondar de cada ano (para o real)."""
        carregados = base.anos_carregados() if base is not None else []
        ano_inicio, ano_fim = entradas.intervalo(
            inicio, fim, ano_corrente=hoje.year, ultimo_carregado=max(carregados, default=None),
            maximo=self._config.intervalo_max_anos,
        )
        pedidos = list(range(ano_inicio, ano_fim + 1))
        usados = [ano for ano in pedidos if ano in carregados]
        if not usados:
            raise AnoNaoCarregado(pedidos)
        empresa = base.empresa(codigo_cvm)
        if empresa is None:
            raise NaoEncontrado(f"a empresa {codigo_cvm} não tem documento na base")

        documentos = base.documentos(codigo_cvm, ano_inicio, ano_fim)
        resultados = base.resultados(codigo_cvm, ano_inicio, ano_fim)
        anos = []
        for ano in pedidos:
            resultado = resultados.get(ano)
            anos.append(respostas.resultado_ano(
                ano,
                carregado=ano in carregados,
                documento=documentos.get(ano),
                resultado=resultado["valores"] if resultado else None,
                motivos=resultado["motivos"] if resultado else {},
                premissas=resultado["premissas"] if resultado else {},
                hoje=hoje,
            ))
        crescimentos = {
            ano: (r["valores"]["crescimento_receita"], r["valores"]["crescimento_lucro"]) for ano, r in resultados.items()
        }
        return {
            "dados": {
                "empresa": {"codigo_cvm": codigo_cvm, "cnpj": empresa["cnpj"], "nome": empresa["nome"]},
                "inicio": ano_inicio,
                "fim": ano_fim,
                "anos": anos,
                "premissas": respostas.premissas(),
            },
            "meta": respostas.meta(base.arquivos(usados)),
        }, crescimentos
