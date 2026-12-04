# Colunas que variam entre bases (TcdId)

Nem toda base tem `TcdId` em TCD3 e TCD5. Erro `invalid column name: TcdId` (260) indica isso.

- Antes de gerar qualquer INSERT: `SELECT COLUMN_NAME FROM SYS.TABLE_COLUMNS WHERE SCHEMA_NAME = <SCHEMA> AND TABLE_NAME IN ('TCD3','TCD5')`.
- Gerador e consultas devem **checar** a coluna, nunca assumi-la.
- Manutenção do método (próxima versão, sem alterar a versão em uso): geradores de TCD3/TCD5, validações com JOIN por `TcdId`,
  limpeza e rollback ainda assumem a coluna e quebram nas bases sem ela.
