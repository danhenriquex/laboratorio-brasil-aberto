"""Gera as fixtures do E9 a partir dos arquivos reais da CVM.

Uso:
    uv run --project experiments/python/indicadores-cvm \
        python contracts/indicadores-cvm/fixtures-cvm/gerar_fixtures.py <pasta-dos-arquivos-reais>

A pasta recebe (e reaproveita, se já existirem) `dfp_cia_aberta_2023.zip`, `dfp_cia_aberta_2024.zip` e
`cad_cia_aberta.csv`, baixados do portal de dados abertos da CVM. Os arquivos reais não são versionados:
só os recortes gravados ao lado deste script.

O que é gerado:
- `dfp_cia_aberta_2023.zip` e `dfp_cia_aberta_2024.zip`: só as empresas de EMPRESAS e só os 7 membros lidos
  pelo serviço, com o mesmo cabeçalho, encoding (ISO-8859-1), separador e fim de linha dos originais;
- `cad_cia_aberta.csv`: as linhas dessas empresas, com as 47 colunas, mas com os contatos e os dados do
  responsável trocados por marcadores sintéticos (nenhum dado pessoal real é versionado);
- os sintéticos derivados do recorte de 2024 (SINTETICOS);
- `origem.json`: URL, `last-modified` e SHA-256 de cada original e SHA-256 de cada recorte.
"""

from __future__ import annotations

import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

import httpx

BASE = "https://dados.cvm.gov.br/dados/CIA_ABERTA"
AQUI = Path(__file__).resolve().parent

EMPRESAS = {
    "009512": "Petrobras: geral, consolidada, não controladores",
    "005410": "WEG: geral, consolidada",
    "022470": "Magazine Luiza: geral, não controladores zero, busca por nome e CNPJ",
    "001023": "Banco do Brasil: instituição financeira",
    "016659": "Porto Seguro: holding de seguros com o plano geral",
    "027839": "CPX Distribuidora: linhas idênticas repetidas (só em 2024)",
    "024805": "Vivara: escala UNIDADE",
    "025496": "Jalles Machado: exercício terminado em março",
    "020478": "PDG Realty: patrimônio líquido negativo",
    "024066": "TCP: só individual, registro cancelado",
    "015539": "Neoenergia: versão 2 do documento em 2024",
    "020524": "Even: comparativo de 2024 diferente do ÚLTIMO de 2023 (reapresentação)",
}

MEMBROS = [
    "dfp_cia_aberta_{ano}.csv",
    "dfp_cia_aberta_BPA_con_{ano}.csv",
    "dfp_cia_aberta_BPA_ind_{ano}.csv",
    "dfp_cia_aberta_BPP_con_{ano}.csv",
    "dfp_cia_aberta_BPP_ind_{ano}.csv",
    "dfp_cia_aberta_DRE_con_{ano}.csv",
    "dfp_cia_aberta_DRE_ind_{ano}.csv",
]

# Colunas do cadastro trocadas por marcadores: endereço e contatos da empresa (o responsável costuma repetir
# o endereço da sede, e o e-mail pode ter nome de pessoa), o
# responsável pela empresa (pessoa física) e o auditor (pode ser pessoa física).
SINTETICO = {
    "LOGRADOURO": "ENDERECO-SINTETICO", "COMPL": "", "BAIRRO": "BAIRRO-SINTETICO", "CEP": "00000000",
    "DDD_TEL": "00", "TEL": "0000-0000", "DDD_FAX": "00", "FAX": "0000-0000",
    "EMAIL": "empresa@exemplo.invalid",
    "RESP": "RESPONSAVEL-SINTETICO", "DT_INI_RESP": "2000-01-01",
    "LOGRADOURO_RESP": "ENDERECO-SINTETICO", "COMPL_RESP": "", "BAIRRO_RESP": "BAIRRO-SINTETICO",
    "MUN_RESP": "MUNICIPIO-SINTETICO", "UF_RESP": "XX", "PAIS_RESP": "BRASIL", "CEP_RESP": "00000000",
    "DDD_TEL_RESP": "00", "TEL_RESP": "0000-0000", "DDD_FAX_RESP": "00", "FAX_RESP": "0000-0000",
    "EMAIL_RESP": "responsavel@exemplo.invalid",
    "CNPJ_AUDITOR": "00.000.000/0000-00", "AUDITOR": "AUDITOR-SINTETICO",
}

ENC = "latin-1"


def baixar(pasta: Path, nome: str, url: str) -> dict:
    destino = pasta / nome
    if not destino.exists():
        with httpx.stream("GET", url, timeout=120, follow_redirects=True) as r:
            r.raise_for_status()
            with destino.open("wb") as f:
                for parte in r.iter_bytes():
                    f.write(parte)
    cabecalho = httpx.head(url, timeout=30).headers
    return {"url": url, "last_modified": cabecalho.get("last-modified"), "sha256": sha256(destino.read_bytes())}


def sha256(dados: bytes) -> str:
    return hashlib.sha256(dados).hexdigest()


def linhas(texto: str) -> tuple[str, list[str]]:
    todas = texto.split("\r\n")
    if todas and todas[-1] == "":
        todas.pop()
    return todas[0], todas[1:]


def coluna(cabecalho: str, nome: str) -> int:
    return cabecalho.split(";").index(nome)


def recortar_zip(original: Path, ano: int) -> dict[str, str]:
    """Devolve {nome do membro: texto recortado} com só as EMPRESAS."""
    saida = {}
    with zipfile.ZipFile(original) as z:
        for modelo in MEMBROS:
            nome = modelo.format(ano=ano)
            cab, corpo = linhas(z.read(nome).decode(ENC))
            i = coluna(cab, "CD_CVM")
            saida[nome] = "\r\n".join([cab] + [l for l in corpo if l.split(";")[i] in EMPRESAS]) + "\r\n"
    return saida


def gravar_zip(destino: Path, membros: dict[str, str]) -> str:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, texto in membros.items():
            info = zipfile.ZipInfo(nome, date_time=(2026, 12, 15, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, texto.encode(ENC))
    destino.write_bytes(buf.getvalue())
    return sha256(buf.getvalue())


def trocar(membros: dict[str, str], nome: str, funcao) -> dict[str, str]:
    novo = dict(membros)
    cab, corpo = linhas(novo[nome])
    novo[nome] = "\r\n".join([cab] + funcao(cab, corpo)) + "\r\n"
    return novo


def sinteticos(m24: dict[str, str]) -> dict[str, dict[str, str]]:
    def repetida(cab, corpo):
        i, c, o, v = (coluna(cab, n) for n in ("CD_CVM", "CD_CONTA", "ORDEM_EXERC", "VL_CONTA"))
        extra = []
        for l in corpo:
            p = l.split(";")
            if p[i] == "005410" and p[c] == "3.01" and p[o] == "ÚLTIMO":
                p[v] = "1.0000000000"
                extra.append(";".join(p))
        assert extra, "WEG sem 3.01 ÚLTIMO"
        return corpo + extra

    def dolar(cab, corpo):
        i, m = coluna(cab, "CD_CVM"), coluna(cab, "MOEDA")
        saida = []
        for l in corpo:
            p = l.split(";")
            if p[i] == "024805":
                p[m] = "DOLAR"
            saida.append(";".join(p))
        return saida

    def sem_neoenergia(cab, corpo):
        i = coluna(cab, "CD_CVM")
        return [l for l in corpo if l.split(";")[i] != "015539"]

    s = {}
    s["dfp_2024_conta_repetida_valores_diferentes.zip"] = trocar(m24, "dfp_cia_aberta_DRE_con_2024.csv", repetida)
    moeda = m24
    for nome in m24:
        if nome != "dfp_cia_aberta_2024.csv":
            moeda = trocar(moeda, nome, dolar)
    s["dfp_2024_moeda_dolar.zip"] = moeda
    sem = m24
    for nome in m24:
        if nome != "dfp_cia_aberta_2024.csv":
            sem = trocar(sem, nome, sem_neoenergia)
    s["dfp_2024_sem_demonstracoes.zip"] = sem
    return s


def recortar_cadastro(original: Path) -> str:
    cab, corpo = linhas(original.read_bytes().decode(ENC).replace("\r\n", "\n").replace("\n", "\r\n"))
    nomes = cab.split(";")
    i = nomes.index("CD_CVM")
    saida = [cab]
    for l in corpo:
        p = l.split(";")
        if len(p) != len(nomes) or p[i].zfill(6) not in EMPRESAS:
            continue
        saida.append(";".join(SINTETICO.get(n, v) if v else v for n, v in zip(nomes, p)))
    return "\r\n".join(saida) + "\r\n"


def main() -> None:
    pasta = Path(sys.argv[1]).resolve()
    pasta.mkdir(parents=True, exist_ok=True)
    origem = {"gerado_em": "2026-12-15", "originais": {}, "recortes": {}}
    for ano in (2023, 2024):
        nome = f"dfp_cia_aberta_{ano}.zip"
        origem["originais"][nome] = baixar(pasta, nome, f"{BASE}/DOC/DFP/DADOS/{nome}")
    origem["originais"]["cad_cia_aberta.csv"] = baixar(pasta, "cad_cia_aberta.csv", f"{BASE}/CAD/DADOS/cad_cia_aberta.csv")

    m23 = recortar_zip(pasta / "dfp_cia_aberta_2023.zip", 2023)
    m24 = recortar_zip(pasta / "dfp_cia_aberta_2024.zip", 2024)
    origem["recortes"]["dfp_cia_aberta_2023.zip"] = gravar_zip(AQUI / "dfp_cia_aberta_2023.zip", m23)
    origem["recortes"]["dfp_cia_aberta_2024.zip"] = gravar_zip(AQUI / "dfp_cia_aberta_2024.zip", m24)
    for nome, membros in sinteticos(m24).items():
        origem["recortes"][nome] = gravar_zip(AQUI / nome, membros)
    corrompido = (AQUI / "dfp_cia_aberta_2024.zip").read_bytes()[:1000]
    (AQUI / "dfp_2024_corrompido.zip").write_bytes(corrompido)
    origem["recortes"]["dfp_2024_corrompido.zip"] = sha256(corrompido)

    cad = recortar_cadastro(pasta / "cad_cia_aberta.csv")
    (AQUI / "cad_cia_aberta.csv").write_bytes(cad.encode(ENC))
    origem["recortes"]["cad_cia_aberta.csv"] = sha256(cad.encode(ENC))

    (AQUI / "origem.json").write_text(json.dumps(origem, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(origem["recortes"], indent=2))


if __name__ == "__main__":
    main()
