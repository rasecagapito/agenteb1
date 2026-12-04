# Validação

Gerador B1: **uma** SELECT de validação (UNION ALL). O INSERT da carga é do analista (ver regra 2 do `AGENTS.md`).

Padrão da grade: Grupo, Check, Valor, Esperado, Resultado (OK/FALHOU).

| Camada | Template | Esperados |
|---|---|---|
| TCD2 | `templates/sql/Q22_TCD2_validar.sql` | COUNT e por prioridade = geração **deste** projeto |
| TCD3 | `templates/sql/Q27_TCD3_validar.sql` | geradores preenchem totais; teste e produção 1:1 = 1 aberto por TCD2; N vigências = total > COUNT TCD2 e abertos = COUNT TCD2 |
| TCD5 | `templates/sql/Q29_TCD5_validar.sql` | total TCD5; TCD3 cobertas; prio skip = 0; OUSG/OSTC = 0 órfãos |
| TCD5 venda vazia | `templates/sql/Q30_TCD5_taxcode_vazio.sql` | listar; se PurTaxCode preenchido e uso de entrada, aceitar até o fiscal dizer o contrário |

Q27 `TaxCode_preenchido > 0` no MI: residual de teste na tela, não da geração TCD3 (que manda NULL). Zerar TaxCode TCD3 e Atualizar.

## Pré e pós-INSERT
Separar no arquivo os esperados pré-INSERT dos pós-INSERT (pré vira falso erro depois de gravar). Esperado pós = linha de base + linhas novas. Conferir a faixa `<OFFSET>+1`..`<OFFSET>+N` e o residual acima do offset. Soma de controle por parte, não só o total.

## Lendo o resultado no gerador B1
COUNT vazio = 0; MIN/MAX vazios = sem linha. Usar `CAST(... AS NVARCHAR)` para ver 0. "[200-48] sucesso" não prova contagem.
TIMESTAMP: comparar com literal `TIMESTAMP 'aaaa-mm-dd 00:00:00'`, não string.
ATCD/ATCD1 (auditoria) divergem do backup após gravar pela tela: não é falha da carga.

Não colar esperados de outro `projeto.nome`.
