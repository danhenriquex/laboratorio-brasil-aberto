"""As fixtures e a sondagem versionadas não levam as propriedades do documento Word (research R8)."""

import pytest

from tests.conftest import FIXTURES, SONDAGEM

PROIBIDOS = ("DocumentProperties", "o:Author", "o:LastAuthor")
ARQUIVOS = sorted(p for pasta in (FIXTURES, SONDAGEM) for p in pasta.iterdir() if p.is_file())


def test_ha_arquivos_para_conferir():
    assert any(p.name == "compilacao-extrato.html" for p in ARQUIVOS)
    assert len(ARQUIVOS) >= 8


@pytest.mark.parametrize("arquivo", ARQUIVOS, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_sem_propriedades_do_documento(arquivo):
    conteudo = arquivo.read_text(encoding="utf-8", errors="replace")
    for proibido in PROIBIDOS:
        assert proibido not in conteudo, f"{arquivo.name} contém {proibido}"
