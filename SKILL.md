---
name: mestre-impostos
description: >-
  Carga de determinação de imposto SAP Business One Brasil (HANA), tipo MI
  (OTCD/TCD1/TCD2/TCD3/TCD5). Usa quando o analista for carregar determinação,
  gerar INSERT TCD, validar Q27/Q29, tratar 80401-9, OBNI, OUSG, lotes HANA,
  ou iniciar um projeto novo de impostos. Cada cliente é um projeto.nome;
  não reutilizar AbsId/BPLId/CardCode de outra carga.
---

# mestre-impostos

Ler `AGENTS.md` e seguir `automation/procedures/carga.md`.

## Obrigatório no arranque
1. Nome do projeto (`config.yaml` → `projeto.nome`) e tag do mestre (`projeto.mestre_versao`). Sem nome, parar.
2. Não copiar IDs, nomes ou totais de outra carga.
3. Extrair mestres **deste** CompanyDB (OBNI, OUSG, OSTC, TCD1 KeyFld).

## Camadas
TCD1 tela → TCD2 INSERT + Atualizar sem 80401-9 → TCD3 → TCD5.
TCD4 = WT, fora do MI.

## Scripts (`scripts/`, detalhe em `scripts/README.md`)
- `gerar_tcd2.py`, `gerar_tcd3.py`, `gerar_tcd5.py`: geram INSERT fatiado por camada.
- `fatiar_inserts.py`: fatia arquivo montado à mão.
- `lib_tcd.py`: leitura de grade, filtro, numeração e validação de vigência (usada pelos geradores).
- Testes: `python -m unittest discover -s tests -q`.

## Templates (`templates/sql/`)
- Extração: `Q01_OTCD`, `Q02_TCD1`, `Q03_OUSG`, `Q04_OSTC`, `Q_OBNI`.
- Validação: `Q22_TCD2_validar`, `Q27_TCD3_validar`, `Q29_TCD5_validar`, `Q30_TCD5_taxcode_vazio`.
- Limpeza: `TCD3_LIMPAR_TAXCODE`, `TCD5_LIMPAR` (MI inteira, só base zerada), `TCD5_LIMPAR_FAIXA` (base em uso).
- `templates/projeto/`: esqueleto do repo da carga.

## Procedimentos (`automation/procedures/`)
`carga.md`, `status.md`, `wrapup.md`, `evoluir.md`, `handoff.md`.

## Learnings (`memory/learnings/`)
Índice em `00-indice.md`. Antes de gravar: `gerador-b1-comandos`, `backup-antes-de-gravar`, `colunas-variaveis-tcdid`,
`offset-base-em-uso`. TCD5: `tcd5-type-override-duvida`. Fechamento: `documento-validacao-cliente`.

## Evolução
Após cada projeto: `automation/procedures/evoluir.md`.
