"""Ponto de entrada: `portal-transparencia` ou `python -m portal_transparencia`.

Sem chave, o serviço sobe assim mesmo: a saúde e a cópia guardada continuam úteis, e as rotas de dados respondem
`servico-nao-configurado` (research.md, R10).
"""

from __future__ import annotations

import sys


def main() -> int:
    import uvicorn

    from portal_transparencia.api import criar_app
    from portal_transparencia.config import Configuracao

    try:
        config = Configuracao.do_ambiente()
    except ValueError as erro:
        print(f"configuração inválida: {erro}", file=sys.stderr)
        return 2
    if config.chave is None:
        print("aviso: TRANSPARENCIA_API_KEY ausente; as rotas de dados vão responder servico-nao-configurado", file=sys.stderr)
    uvicorn.run(criar_app(config), host=config.host, port=config.porta, log_level="warning", access_log=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
