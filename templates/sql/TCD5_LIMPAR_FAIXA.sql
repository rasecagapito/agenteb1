-- Limpar SÓ a faixa nova da TCD5 (base em uso). Rollback ou relançar depois de unique AbsId.
-- Substituir <FAIXA_INI> por <OFFSET>+1 e <FAIXA_FIM> por <OFFSET>+N (OFFSET = MAX("AbsId") da TCD5 medido ANTES da carga).
-- Não depende da coluna TcdId (ela não existe em toda base). Faixa vem só do AbsId.
-- Guardrail: DELETE em TCD* exige confirmação humana. Um comando por colagem no gerador B1.

-- 1) Conferir o que será apagado (esperado = linhas geradas pela carga, nenhuma a mais):
SELECT COUNT(*) AS "a_apagar"
FROM TCD5
WHERE "AbsId" BETWEEN <FAIXA_INI> AND <FAIXA_FIM>

-- 2) Só depois de conferir, executar em comando separado:
-- DELETE FROM TCD5 WHERE "AbsId" BETWEEN <FAIXA_INI> AND <FAIXA_FIM>
