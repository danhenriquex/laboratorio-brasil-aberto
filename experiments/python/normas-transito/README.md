# normas-transito (E10)

Serviço do laboratório que responde o texto vigente dos dispositivos do Código de Trânsito Brasileiro (Lei nº 9.503/1997). Cada resposta traz o estado do dispositivo (em vigor, revogado, vetado), as alterações, a vigência como a fonte escreve e a citação completa. O serviço também oferece o roteiro "acidente de trânsito" e as orientações de órgãos públicos, separadas do texto da lei.

- Especificação, plano e decisões: `specs/012-normas-transito/`.
- Contrato: `contracts/normas-transito/openapi.yaml`.
- Fonte: compilação vigente da Câmara dos Deputados publicada no normas.leg.br, sob licença CC BY 4.0 (research R3).

As respostas não são aconselhamento jurídico. O serviço mostra o texto oficial e a orientação publicada, com a fonte de cada um.

## Comandos

```bash
uv sync
uv run pytest                # suíte sem rede
uv run normas-transito       # http://127.0.0.1:8010
```

Scripts de verificação real (usam rede, não rodam nos testes): `scripts/verificar_compilacao.py` (leitura da compilação inteira), `scripts/medir_p95.py` (tempo de resposta e fonte fora do ar) e `scripts/conferir_orientacoes.py` (trechos das orientações ainda nas páginas). O roteiro de validação completo está em `specs/012-normas-transito/quickstart.md`.

## Variáveis

| Variável | Padrão | Uso |
|---|---|---|
| `NORMAS_TRANSITO_HOST` | `127.0.0.1` | endereço |
| `NORMAS_TRANSITO_PORTA` | `8010` | porta |
| `NORMAS_TRANSITO_URL_BASE` | `https://normas.leg.br/api/public` | API pública do normas.leg.br |
| `NORMAS_TRANSITO_PRAZO_FONTE_S` | `15` | prazo de cada consulta à fonte |
| `NORMAS_TRANSITO_VALIDADE_H` | `24` | validade da cópia guardada |
| `NORMAS_TRANSITO_DIR_DADOS` | `dados` | pasta da cópia guardada (fora do Git) |
| `NORMAS_TRANSITO_MINIMO_ARTIGOS` | `341` | abaixo disso, a leitura da compilação é recusada (FR-012) |
