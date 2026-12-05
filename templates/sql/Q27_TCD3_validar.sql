-- Q27 | TCD3 — UMA query. SÓ a faixa desta carga. Substituir ESPERADO pelos totais DESTA carga.
-- Substituir <FAIXA_INI> por <OFFSET>+1 e <FAIXA_FIM> por <OFFSET>+N (OFFSET = MAX("AbsId") da TCD3 medido ANTES da carga).
-- Tipo MI pela hierarquia: TCD3 -> TCD2 -> TCD1 -> OTCD.TcdType = 'MI'. Não usa TcdId de TCD3 (a coluna não existe em toda base).
-- Teste / producao 1:1: 1 aberto por TCD2, EfctTo NULL, TaxCode NULL.
-- N vigencias (TCD3_CARGA): total > COUNT TCD2; abertos = COUNT TCD2 (1 por regra).

SELECT
  CAST('TCD3_total' AS NVARCHAR(40)) AS "Check",
  CAST(COUNT(*) AS NVARCHAR(50)) AS "Valor"
FROM TCD3 T3
INNER JOIN TCD2 T2 ON T3."Tcd2Id" = T2."AbsId"
INNER JOIN TCD1 T1 ON T2."Tcd1Id" = T1."AbsId"
INNER JOIN OTCD T0 ON T1."TcdId" = T0."AbsId"
WHERE T0."TcdType" = 'MI'
  AND T3."AbsId" BETWEEN <FAIXA_INI> AND <FAIXA_FIM>

UNION ALL
SELECT 'TCD3_abertos', CAST(COUNT(*) AS NVARCHAR(50))
FROM TCD3 T3
INNER JOIN TCD2 T2 ON T3."Tcd2Id" = T2."AbsId"
INNER JOIN TCD1 T1 ON T2."Tcd1Id" = T1."AbsId"
INNER JOIN OTCD T0 ON T1."TcdId" = T0."AbsId"
WHERE T0."TcdType" = 'MI'
  AND T3."AbsId" BETWEEN <FAIXA_INI> AND <FAIXA_FIM> AND T3."EfctTo" IS NULL

UNION ALL
SELECT 'TCD3_EfctTo_2099', CAST(COUNT(*) AS NVARCHAR(50))
FROM TCD3 T3
INNER JOIN TCD2 T2 ON T3."Tcd2Id" = T2."AbsId"
INNER JOIN TCD1 T1 ON T2."Tcd1Id" = T1."AbsId"
INNER JOIN OTCD T0 ON T1."TcdId" = T0."AbsId"
WHERE T0."TcdType" = 'MI'
  AND T3."AbsId" BETWEEN <FAIXA_INI> AND <FAIXA_FIM> AND T3."EfctTo" = TIMESTAMP '2099-12-31 00:00:00'

UNION ALL
SELECT 'TaxCode_preenchido', CAST(COUNT(*) AS NVARCHAR(50))
FROM TCD3 T3
INNER JOIN TCD2 T2 ON T3."Tcd2Id" = T2."AbsId"
INNER JOIN TCD1 T1 ON T2."Tcd1Id" = T1."AbsId"
INNER JOIN OTCD T0 ON T1."TcdId" = T0."AbsId"
WHERE T0."TcdType" = 'MI'
  AND T3."AbsId" BETWEEN <FAIXA_INI> AND <FAIXA_FIM> AND T3."TaxCode" IS NOT NULL

ORDER BY 1
-- Sempre: EfctTo_2099 = 0, TaxCode_preenchido = 0.
-- Teste / producao 1:1: abertos = total = COUNT TCD2 desta carga.
-- N vigencias:          abertos = COUNT TCD2; total = COUNT da geracao TCD3.
