# Gerador de consultas do B1: limites e formato

O gerador executa **um comando por vez** e repassa DDL/DML ao HANA.

## Tamanho da colagem
- A colagem corta perto de 29.748 caracteres. Partes de até 250 tuplas de INSERT (~19k caracteres) colam bem.
- Lote = o **menor** entre 500 (regra 9) e o que a colagem aceita. Nesta ferramenta, 250 tuplas por parte.
- No HANA Studio o limite é outro (500 passa); o gerador B1 é o gargalo.

## Um comando por colagem
- Arquivo com vários comandos falha (erro 362 quando o schema ainda não existe).
- Bloco `DO BEGIN ... END` não funcionou nesta ferramenta.
- Cada comando é colado e executado separado (CREATE SCHEMA, depois cada CREATE TABLE, depois cada INSERT).

## Formato de INSERT
```
INSERT INTO <SCHEMA>.<TABELA> (colunas)
SELECT ... FROM DUMMY
UNION ALL SELECT ... FROM DUMMY;
```
- `;` só no fim. Sem `COMMIT`.
- NULL como `CAST(NULL AS tipo)`.
- TIMESTAMP como literal `TIMESTAMP 'aaaa-mm-dd 00:00:00'`.
- `;` dentro de comentário é risco: não usar.
- Comparar coluna TIMESTAMP com TIMESTAMP literal, nunca com string.

## Ler o resultado
- Export: COUNT vazio = 0 (a grade mostra branco). MIN/MAX vazios = sem linha.
- Para ver 0 explícito: `CAST(COUNT(*) AS NVARCHAR)`.
- "Operação completada com sucesso [200-48]" não prova contagem. A prova é o COUNT.
