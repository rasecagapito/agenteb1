# Carga TCD — método (válido para qualquer projeto)

Antes de gerar SQL: `projeto.nome` preenchido. Extrair TCD1/OBNI/OUSG/OSTC **deste** CompanyDB.

## TCD1
Cadastrar prioridades na tela Definição. Os números KeyFld (25, 6, 17…) são **desta** definição, não de outro cliente. UDF 17 pode repetir na tupla; o SAP distingue pelo picker.

Query: `templates/sql/Q02_TCD1.sql`. Preencher `tcd1` e `chaves_por_prioridade` no config deste projeto.

## TCD2
Uma linha por combinação de valores das chaves da prioridade. Slot sem valor = `NULL`, nunca `"0"`.
Tipo tributário da empresa = `OBNI.ID` do IndexType descoberto aqui (query `Q_OBNI.sql`). Não gravar BPL2.TributType (11–14 etc.).
Grupo de itens: mapear nome da planilha → `OITB.ItmsGrpCod` **deste** SAP (`mapeamentos.grupo_item`).
Prioridade que o SAP recusar (filial/PN inexistente): colocar em `skip_prioridades` **deste** config. Não pular “a 21” por hábito.

Gerar: `scripts/gerar_tcd2.py`. Validar: `templates/sql/Q22_TCD2_validar.sql` (totais saem da geração).

## TCD3
MI: `TaxCode` fica NULL. Código é TCD5.

- **Teste** (`tcd3.modo_teste: true`): 1 período aberto por TCD2. `EfctFrom` = `tcd3.test_from` combinado com o cliente. `EfctTo` = NULL.
- **Produção 1:1** (`modo_teste: false`): vigências nas colunas `EfctFrom`/`EfctTo` da grade TCD2.
- **Produção N:1** (`TCD3/TCD3_CARGA.xlsx`): várias vigências para a mesma combinação. Tem precedência.

Data faltando, período sobreposto, dois períodos abertos na mesma TCD2 ou TCD2 sem vigência → o gerador para. Não gera parcial: período sobreposto torna a determinação ambígua no SAP.

Nunca gravar `2099-12-31` em `EfctTo`.

## TCD5
`Tcd3Id` vem da `TCD3_GRADE` desta carga (AbsId da TCD3 deste ambiente). Não supor igualdade com o AbsId da TCD2: a ligação é pela grade, não pelo número.
UsageCode = `OUSG.ID` desta extração. Texto da planilha não entra. Sem match → bloquear linha (aba BLOQUEADOS), não inventar ID.
TaxCode/Exp/Pur devem existir em OSTC desta base. Utilização só de compra pode ter TaxCode (venda) vazio e PurTaxCode preenchido — não tratar como lote falho sem olhar Q30.

Lote: todas as camadas saem fatiadas em `hana.batch_size` (500) ou menos. No gerador de consultas do B1 a colagem corta perto de 29.748 caracteres: usar partes de até 250 tuplas. Arquivo único grande → *SQL console content is too large* / 257. Um comando por colagem; `DO BEGIN` não funciona. Ver `memory/learnings/gerador-b1-comandos.md`.
Unique constraint em AbsId → limpar **só a faixa** (`<FAIXA_INI>`..`<FAIXA_FIM>`) antes de relançar; nunca apagar o MI inteiro.

## Antes de gravar
1. Backup em schema próprio `<BKP_PROJETO_AMBIENTE>` (OTCD, TCD1..TCD5, ATCD, ATCD1), conferido por COUNT e EXCEPT. Ver `backup-antes-de-gravar.md`.
2. Colunas: conferir `TcdId` em TCD3/TCD5 via `SYS.TABLE_COLUMNS`. Ver `colunas-variaveis-tcdid.md`.
3. Medir `MAX("AbsId")` de TCD2, TCD3 e TCD5 (independentes) e gravar `<OFFSET>` por camada. DispOrder da TCD2: deslocar por max+1 por prioridade. Ver `offset-base-em-uso.md`.
4. Soma de controle por parte (contagem, soma de chaves e de UsageCode) para comparar após colar.

## TCD5: Type, override, dúvida
Ver `tcd5-type-override-duvida.md`. Override por chave da linha (nunca AbsId), com código validado em OSTC e aprovação do analista. Linha com dúvida não sobe: vai ao relatório como "não subiu".

## Documento para o cliente
Ver `documento-validacao-cliente.md`.

## Gate de tela
Depois de cada camada: Definição → Atualizar. INSERT HANA não substitui Atualizar. Não gravar a camada seguinte antes de validar a anterior. 80401-9 `[Tabela - valor]` = valor inexistente no combo. Corrigir mestre ou de-para; reimportar só a camada quebrada. Não apagar TCD1 nem OBNI já certos.
