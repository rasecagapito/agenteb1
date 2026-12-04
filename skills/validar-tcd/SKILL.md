---
name: validar-tcd
description: Use para validar camadas TCD2, TCD3 e TCD5 com as queries Q22, Q27, Q29 e Q30. Gatilhos: validar TCD, conferir carga, esperado pós-INSERT, TaxCode vazio.
---

Siga o padrão de grade (Grupo, Check, Valor, Esperado, Resultado). Separe esperados pré e pós-INSERT. Não cole esperados de outro projeto.

- ${CLAUDE_PLUGIN_ROOT}/context/validacao.md
- ${CLAUDE_PLUGIN_ROOT}/templates/sql/Q22_TCD2_validar.sql
- ${CLAUDE_PLUGIN_ROOT}/templates/sql/Q27_TCD3_validar.sql
- ${CLAUDE_PLUGIN_ROOT}/templates/sql/Q29_TCD5_validar.sql
- ${CLAUDE_PLUGIN_ROOT}/templates/sql/Q30_TCD5_taxcode_vazio.sql
