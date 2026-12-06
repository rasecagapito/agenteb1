# Changelog

Formato: [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/). Versionamento adaptado ao método:

- **MAJOR** — doutrina ou estrutura muda; regra que invalida carga feita na versão anterior.
- **MINOR** — método, query de validação, lookup ou script novo.
- **PATCH** — correção de texto, exemplo ou bug de gerador, sem mudar método.

Toda carga registra em que versão rodou (`projeto.mestre_versao`). Não trocar de versão no meio de uma carga.

## [Não publicado]

## [1.8.0] — 2026-12-05

### Adicionado
- Offset de AbsId (TCD2, TCD3, TCD5) e de DispOrder aplicado pelos geradores, para carga em base em uso; chave do `disp_order_max` é o `AbsId_TCD1`.
- Detecção da coluna `TcdId` em TCD3/TCD5 em vez de assumir que existe.
- Teste ponta a ponta sem HANA (`tests/test_fluxo_ponta_a_ponta.py`): gerar TCD2 → TCD3 → TCD5 → exportar canônico, com ligação exata pai/filho e asserts do SQL da TCD3 (EfctTo NULL na vigência aberta, TaxCode NULL, TcdId do OTCD).
- Linha de instalação do plugin pelo marketplace do repositório no `README.md`.

### Corrigido
- Validadores: Q22/Q27/Q29 contam só a faixa da carga e filtram a MI pela hierarquia TCD; Q27 compara EfctTo com TIMESTAMP literal; Q29 sem JOINs mortos.
- TCD5 valida `AbsId_TCD3` contra a faixa da carga; exportador não gera ligação errada com offset e aceita KeyFld_V ausente como NULL.
- `config.example.yaml` com chaves de offset, colunas e `disp_order_max`, sem desligar a guarda de DispOrder.

### Documentação
- AbsId deslocado por offset não é igual entre camadas: a ligação é pela grade (`context/carga-tcd.md`, `scripts/README.md`, learnings).

## [1.7.0] — 2026-12-04

### Alterado
- Contrato do exportador canônico (`scripts/exportar_canonico.py`): a saída é um mapa com chaves nomeadas (`TcdType`, `tcd1`, `combinacoes`, `usos`), não mais a lista de prioridades.
- KeyFld por prioridade vem do extrato Q02 (`TCD1/TCD1_EXTRATO.xlsx`), ligado por `AbsId_TCD1` quando existe e por prioridade; divergência ou ausência é erro.
- UsageCode carrega descrição: extrato OUSG em HANA (`OUSG/OUSG_HANA.xlsx`) primeiro, SQL (`OUSG/OUSG_SQL.xlsx`) como fallback; nenhum dos dois é erro. Descrição nunca é inventada.

### Adicionado
- `LICENSE` (MIT) e `"license": "MIT"` no `plugin.json`.

## [1.6.0] — 2026-12-04

### Adicionado
- Empacotamento de plugin (`.claude-plugin/plugin.json` e `marketplace.json`) e 8 skills finas em `skills/` que apontam para os arquivos do método via `${CLAUDE_PLUGIN_ROOT}`.
- `tests/test_plugin_versoes.py`: igualdade entre `VERSION`, `plugin.json` e `marketplace.json`, e frontmatter das skills.

### Não alterado
- Método, geradores, validações, comandos em `.claude/commands/` e roteador.

### Em aberto
- Campos `author`, `license` e `repository` do plugin, e validação com `claude plugin validate` se o CLI estiver disponível.

## [1.5.0] — 2026-12-04

### Adicionado
- `scripts/exportar_canonico.py` gera JSON canônico N5 (mapa de combinações, vigências e utilizações) a partir das grades TCD2/TCD3/TCD5, sem AbsId, com erro explícito para data inválida, sobreposição e período invertido. Testes em `tests/test_exportar_canonico.py`.
- Roteador de modelos Jev (`.claude/router/`, agentes `rapido`/`padrao`/`profundo`, `.claude/settings.json` com modelo `haiku`). A chave fica só na variável de ambiente `TYPESAFE_API_KEY`.

### Não alterado
- Geradores SQL, validações e `lib_tcd.py`.

### Em aberto
- Formato do JSON (lista ou mapa), origem dos KeyFld da TCD1 na grade e chave de UsageCode (ID + descrição). Podem mudar o contrato em 1.5.x.

## [1.4.0] — 2026-12-04

Reconcilia duas linhas de trabalho que usaram o número 1.3.0 com conteúdo diferente. Nenhuma tag `v1.3.0`
foi publicada neste repositório; a numeração segue em 1.4.0 para não colidir com a outra linha.

### Adicionado
- Learnings: `gerador-b1-comandos.md`, `backup-antes-de-gravar.md`, `colunas-variaveis-tcdid.md`,
  `offset-base-em-uso.md`, `tcd5-type-override-duvida.md`, `documento-validacao-cliente.md`.
- Regra de lote = menor entre 500 e o que a colagem do gerador B1 aceita (250 tuplas; corte perto de 29.748 caracteres).
- Um comando por colagem; formato de INSERT para o gerador B1; leitura de COUNT/MIN/MAX vazios.
- Backup em schema próprio antes de gravar; offset de AbsId por camada e DispOrder deslocado; esperados pré e pós-INSERT;
  soma de controle por parte; limpeza só por faixa; override por chave da linha; linha com dúvida não sobe.
- `templates/sql/TCD5_LIMPAR_FAIXA.sql`: limpeza restrita à faixa `<FAIXA_INI>`..`<FAIXA_FIM>`, com SELECT de
  conferência antes do DELETE e sem depender de `TcdId`.
- Em `offset-base-em-uso.md`: `Tcd2Id` da TCD3 aponta o AbsId já deslocado; seleção da origem pela chave.
- `SKILL.md` lista scripts, templates, procedimentos e learnings existentes.

### Alterado
- `TCD5_LIMPAR.sql` ganhou aviso: apaga a MI inteira, só para base zerada.
- Regra 2 do `AGENTS.md`: INSERT no HANA Studio; se o analista gravar pelo gerador B1, valem as regras de
  `gerador-b1-comandos.md`. Antes, `arquitetura.md`, `validacao.md` e `hana-lotes.md` diziam que o gerador B1 não
  executa INSERT, contradizendo a regra de 250 tuplas.
- `formatacao.md` aponta para `gerador-b1-comandos.md` em vez de repetir o formato do INSERT.
- `README.md`: versão deixa de ser fixa; lote atualizado.
- `produto.md`: "Analista de implantação" no lugar do nome de empresa; `destinatario` do consultor: `cliente|analista`.

### Corrigido
- `README.md` citava totais de uma carga real (dado de caso); removidos.
- Acentuação ("Definição") em `AGENTS.md` e `carga.md`; `carga.md` passo 4 passa a exigir Definição → Atualizar.

### Reconciliação com a linha de referência (também 1.3.0, conteúdo diferente)
- Mantido o texto mais específico: lote 250 tuplas no gerador B1 e DispOrder = max+1 por prioridade, com a ressalva
  da referência de que `DispOrder` ausente = AbsId só vale em base zerada.
- `TCD5_LIMPAR_FAIXA.sql` da referência filtra por `TcdId`; aqui filtra só por AbsId (a coluna não existe em toda base).
- Não trazido (é código): `offset.*` nos geradores, AbsId próprio da TCD3, testes novos e validação por faixa.

### Em aberto (manutenção do método)
- Geradores, consultas de validação por JOIN em `TcdId`, limpeza e rollback ainda assumem `TcdId` em TCD3/TCD5.
  Corrigir para checar a coluna.
- Offset de AbsId está descrito como regra; os geradores ainda não o aplicam (`offset.tcd2|tcd3|tcd5`,
  sequência própria de AbsId na TCD3).
- Q22, Q27 e Q29 contam a MI inteira; em base em uso o esperado é linha de base + novos. Variantes por faixa.
- Montar as grades `TCD2_CARGA` e `TCD5_CARGA` a partir da planilha fiscal continua manual.

## [1.2.1] — 2026-08-28

### Corrigido
- `Q27_TCD3_validar.sql` e `context/validacao.md` afirmavam `abertos = total = COUNT TCD2`.
  Com N vigências (1.2.0) o total é maior que o COUNT da TCD2 e só os abertos batem —
  o esperado desatualizado faria a validação parecer falha numa carga correta.

## [1.2.0] — 2026-08-28

### Adicionado
- `TCD3/TCD3_CARGA.xlsx` (opcional): N vigências por TCD2, para a combinação de chaves que
  muda de código ao longo do tempo. Tem precedência sobre `modo_teste` e sobre a produção 1:1.
  Colunas `AbsId_TCD2`, `EfctFrom`, `EfctTo`.
- Validação de vigência antes de gerar: períodos sobrepostos na mesma TCD2, mais de um período
  aberto na mesma TCD2, `AbsId_TCD2` fora da grade e TCD2 sem nenhuma vigência interrompem a
  geração. Sobreposição tornaria a determinação ambígua no SAP e só apareceria na tela.
- Grades exportadas — `TCD2/TCD2_GRADE.xlsx` e `TCD3/TCD3_GRADE.xlsx` — já filtradas e
  numeradas, para a camada seguinte referenciar AbsId em vez de adivinhar.
- Learning `vigencia-tcd3.md`. Testes: 17 casos.

### Em aberto
- Montar `TCD2_CARGA.xlsx` / `TCD5_CARGA.xlsx` a partir da planilha fiscal continua manual.
  Automatizar exigiria fixar o formato da planilha sem ter uma em mãos.

## [1.1.0] — 2026-08-28

### Corrigido
- `gerar_tcd3.py` ignorava `skip_prioridades`: a TCD2 filtrava e renumerava, a TCD3 lia o
  arquivo cru e emitia `Tcd2Id` para AbsId que nunca entrou na TCD2. Quebrava só no Q27,
  depois do INSERT. TCD2 e TCD3 passam a ler a grade pelo mesmo `lib_tcd.ler_grade_tcd2`,
  que concentra filtro, ordenação e numeração.

### Adicionado
- TCD3 de produção: vigências das colunas `EfctFrom`/`EfctTo` da grade TCD2. `EfctTo` vazio
  ou `2099-12-31` vira `NULL`; data faltando ou período invertido interrompe a geração em vez
  de gerar parcial. Limitação declarada: uma vigência por combinação (1:1 TCD2→TCD3).
- `hana.batch_size` vale para TCD2, TCD3 e TCD5 — as três já saem fatiadas.
  `tcd5.batch_size` continua aceito como legado.
- `tests/` com 10 casos em `unittest` (sem dependência nova): alinhamento TCD2/TCD3 sob skip,
  produção da TCD3, `NULL` em slot vazio, fatiamento.
- Contrato das grades de entrada documentado em `scripts/README.md`.
- Learning `grade-unica.md`.

## [1.0.0] — 2026-08-27

### Adicionado
- Cérebro multi-harness `AGENTS.md` + ponteiros Claude/Gemini/Cursor e `providers/registry.md`.
- Módulos `context/`: produto, arquitetura, carga-tcd, lookups, formatação, validação, evolução, stack.
- Workers: carga-sap, consultor, documentador.
- Procedures: carga, status, wrapup, handoff, evoluir.
- Geradores `scripts/`: TCD2, TCD3 (modo teste), TCD5 com bloqueio por OUSG ausente, fatiador de lotes.
- Templates SQL: extração (Q01–Q04, Q_OBNI) e validação (Q22, Q27, Q29, Q30) + limpeza TCD3/TCD5.
- Learnings de método: ordem de camadas, 80401-9, OBNI, OUSG, NULLs, lotes HANA, teste vs produção, TaxCode de compra, identidade funcional.
- Versionamento: `VERSION`, este changelog, `projeto.mestre_versao` no config e pin de tag por carga.
- `templates/projeto/` — esqueleto do repositório de carga (onde o dado do cliente fica).

### Regra de privacidade
- Nenhum arquivo deste repo nomeia cliente, base ou carga (`AGENTS.md` regra 11).
- Pasta de casos por cliente não existe. Lição sobe anônima ou não sobe.
