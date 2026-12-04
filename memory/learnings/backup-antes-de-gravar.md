# Backup antes de gravar

Antes de qualquer INSERT na determinação, criar schema separado `<BKP_PROJETO_AMBIENTE>` com cópias de
OTCD, TCD1, TCD2, TCD3, TCD4, TCD5, ATCD e ATCD1, com sufixo de data.

- Conferir cada cópia: COUNT igual e `EXCEPT` nos dois sentidos = 0.
- ATCD e ATCD1 são auditoria: divergem depois de gravar pela tela. Não é falha da carga.
- Produção usa backup com nome próprio (`<BKP_PROJETO_PRD>`). Nunca reaproveitar o backup de outro ambiente.
- Sem privilégio de CREATE SCHEMA: pedir antes de começar, não no meio da carga.
- Cada comando do backup é colado separado (ver `gerador-b1-comandos.md`).
