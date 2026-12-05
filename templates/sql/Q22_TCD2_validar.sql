-- Q22 | TCD2 depois do INSERT — SÓ a faixa desta carga (não conta a MI inteira).
-- Substituir <FAIXA_INI> por <OFFSET>+1 e <FAIXA_FIM> por <OFFSET>+N (OFFSET = MAX("AbsId") da TCD2 medido ANTES da carga).
-- Totais DESTE projeto (não colar COUNT de outro nome).
SELECT T1."Priority" AS "Prioridade", COUNT(*) AS "Qtd_TCD2"
FROM TCD2 T2
INNER JOIN TCD1 T1 ON T2."Tcd1Id" = T1."AbsId"
INNER JOIN OTCD T0 ON T1."TcdId" = T0."AbsId"
WHERE T0."TcdType" = 'MI'
  AND T2."AbsId" BETWEEN <FAIXA_INI> AND <FAIXA_FIM>
GROUP BY T1."Priority"
ORDER BY T1."Priority";

SELECT COUNT(*) AS "TCD2_total"
FROM TCD2 T2
INNER JOIN TCD1 T1 ON T2."Tcd1Id" = T1."AbsId"
INNER JOIN OTCD T0 ON T1."TcdId" = T0."AbsId"
WHERE T0."TcdType" = 'MI'
  AND T2."AbsId" BETWEEN <FAIXA_INI> AND <FAIXA_FIM>;
-- Esperado = linhas geradas neste projeto.nome (N).
