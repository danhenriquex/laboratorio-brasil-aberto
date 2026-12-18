"""Ponto de entrada dos comandos de medição; cada passo é acrescentado pela tarefa que o implementa."""

import sys


def main() -> None:
    print("comandos: ainda nenhum", file=sys.stderr)
    sys.exit(2)


if __name__ == "__main__":
    main()
