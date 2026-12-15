"""Ponto de entrada: `indicadores-cvm` ou `python -m indicadores_cvm`.

`--base-exemplo` sobe o serviço sem rede, numa pasta temporária, e carrega 2023 e 2024 das fixtures pela mesma carga
de sempre: a fonte da CVM é trocada por um transporte que serve os arquivos de `contracts/indicadores-cvm/fixtures-cvm`.
"""

from __future__ import annotations

import argparse
import dataclasses
import sys
import tempfile
from pathlib import Path

ANOS_EXEMPLO = (2023, 2024)


def pasta_das_fixtures() -> Path:
    for pasta in Path(__file__).resolve().parents:
        candidata = pasta / "contracts" / "indicadores-cvm" / "fixtures-cvm"
        if candidata.is_dir():
            return candidata
    raise FileNotFoundError("as fixtures da CVM não foram encontradas (contracts/indicadores-cvm/fixtures-cvm)")


def transporte_das_fixtures(pasta: Path):
    """Responde às URLs da CVM com os arquivos locais das fixtures."""
    import httpx

    def responder(pedido: httpx.Request) -> httpx.Response:
        caminho = pasta / Path(pedido.url.path).name
        if not caminho.is_file() or caminho.suffix not in (".zip", ".csv"):
            return httpx.Response(404)
        return httpx.Response(200, content=caminho.read_bytes())

    return httpx.MockTransport(responder)


def main(argv: list[str] | None = None) -> int:
    import uvicorn

    from indicadores_cvm.api import criar_app
    from indicadores_cvm.config import Configuracao
    from indicadores_cvm.fonte_cvm import FonteCVM
    from indicadores_cvm.relogio import RelogioSistema

    parser = argparse.ArgumentParser(prog="indicadores-cvm")
    parser.add_argument("--base-exemplo", action="store_true", help="carrega 2023 e 2024 das fixtures, sem rede")
    argumentos = parser.parse_args(argv)
    try:
        config = Configuracao.do_ambiente()
    except ValueError as erro:
        print(f"configuração inválida: {erro}", file=sys.stderr)
        return 2
    extras = {}
    if argumentos.base_exemplo:
        config = dataclasses.replace(config, dados=Path(tempfile.mkdtemp(prefix="indicadores-cvm-")))
        relogio = RelogioSistema()
        extras = {
            "relogio": relogio,
            "fonte": FonteCVM(config, relogio, transporte=transporte_das_fixtures(pasta_das_fixtures())),
            "cargas_iniciais": [ANOS_EXEMPLO],
        }
        print(f"base de exemplo em {config.dados} (fixtures de {ANOS_EXEMPLO[0]} e {ANOS_EXEMPLO[1]})", file=sys.stderr)
    uvicorn.run(criar_app(config, **extras), host=config.host, port=config.porta, log_level="warning", access_log=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
