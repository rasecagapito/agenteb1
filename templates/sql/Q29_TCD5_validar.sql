-- Q29 | TCD5 — UMA query. SÓ a faixa desta carga. Totais = geração DESTE projeto.nome
-- Substituir <FAIXA_INI> por <OFFSET>+1 e <FAIXA_FIM> por <OFFSET>+N (OFFSET = MAX("AbsId") da TCD5 medido ANTES da carga).
-- Tipo MI pela hierarquia: TCD5 -> TCD3 -> TCD2 -> TCD1 -> OTCD.TcdType = 'MI'. Não usa TcdId de TCD5 (a coluna não existe em toda base).
-- TCD5_sem_TCD3 usa LEFT JOIN: o órfão não tem cadeia para ler o tipo, então o MI entra no ON e o órfão continua contado.

SELECT
  CAST('TCD5_total' AS NVARCHAR(40)) AS "Check",
  CAST(COUNT(*) AS NVARCHAR(50)) AS "Valor"
FROM TCD5 T5
INNER JOIN TCD3 T3 ON T5."Tcd3Id" = T3."AbsId"
INNER JOIN TCD2 T2 ON T3."Tcd2Id" = T2."AbsId"
INNER JOIN TCD1 T1 ON T2."Tcd1Id" = T1."AbsId"
INNER JOIN OTCD T0 ON T1."TcdId" = T0."AbsId"
WHERE T0."TcdType" = 'MI'
  AND T5."AbsId" BETWEEN <FAIXA_INI> AND <FAIXA_FIM>

UNION ALL
SELECT 'UsageCode_vazio', CAST(COUNT(*) AS NVARCHAR(50))
FROM TCD5 T5
INNER JOIN TCD3 T3 ON T5."Tcd3Id" = T3."AbsId"
INNER JOIN TCD2 T2 ON T3."Tcd2Id" = T2."AbsId"
INNER JOIN TCD1 T1 ON T2."Tcd1Id" = T1."AbsId"
INNER JOIN OTCD T0 ON T1."TcdId" = T0."AbsId"
WHERE T0."TcdType" = 'MI'
  AND T5."AbsId" BETWEEN <FAIXA_INI> AND <FAIXA_FIM> AND T5."UsageCode" IS NULL

UNION ALL
SELECT 'Usage_nao_OUSG', CAST(COUNT(*) AS NVARCHAR(50))
FROM TCD5 T5
INNER JOIN TCD3 T3 ON T5."Tcd3Id" = T3."AbsId"
INNER JOIN TCD2 T2 ON T3."Tcd2Id" = T2."AbsId"
INNER JOIN TCD1 T1 ON T2."Tcd1Id" = T1."AbsId"
INNER JOIN OTCD T0 ON T1."TcdId" = T0."AbsId"
WHERE T0."TcdType" = 'MI'
  AND T5."AbsId" BETWEEN <FAIXA_INI> AND <FAIXA_FIM>
  AND NOT EXISTS (SELECT 1 FROM OUSG U WHERE U."ID" = T5."UsageCode")

UNION ALL
SELECT 'TaxCode_nao_OSTC', CAST(COUNT(*) AS NVARCHAR(50))
FROM TCD5 T5
INNER JOIN TCD3 T3 ON T5."Tcd3Id" = T3."AbsId"
INNER JOIN TCD2 T2 ON T3."Tcd2Id" = T2."AbsId"
INNER JOIN TCD1 T1 ON T2."Tcd1Id" = T1."AbsId"
INNER JOIN OTCD T0 ON T1."TcdId" = T0."AbsId"
WHERE T0."TcdType" = 'MI'
  AND T5."AbsId" BETWEEN <FAIXA_INI> AND <FAIXA_FIM>
  AND T5."TaxCode" IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM OSTC S WHERE S."Code" = T5."TaxCode")

UNION ALL
SELECT 'TCD5_sem_TCD3', CAST(COUNT(*) AS NVARCHAR(50))
FROM TCD5 T5
LEFT JOIN TCD3 T3 ON T5."Tcd3Id" = T3."AbsId"
LEFT JOIN TCD2 T2 ON T3."Tcd2Id" = T2."AbsId"
LEFT JOIN TCD1 T1 ON T2."Tcd1Id" = T1."AbsId"
LEFT JOIN OTCD T0 ON T1."TcdId" = T0."AbsId" AND T0."TcdType" = 'MI'
WHERE T5."AbsId" BETWEEN <FAIXA_INI> AND <FAIXA_FIM>
  AND T3."AbsId" IS NULL

ORDER BY 1
-- UsageCode_vazio, Usage_nao_OUSG, TaxCode_nao_OSTC, TCD5_sem_TCD3 = 0
