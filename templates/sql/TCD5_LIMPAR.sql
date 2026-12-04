-- Limpar TCD5 da determinação MI deste CompanyDB antes de relançar (unique AbsId)
-- ATENÇÃO: apaga a TCD5 INTEIRA da MI. Só para base zerada / carga que criou toda a determinação.
-- Base em uso (outras determinações já gravadas): NÃO usar. Usar TCD5_LIMPAR_FAIXA.sql.
DELETE FROM TCD5
WHERE "TcdId" IN (SELECT T0."AbsId" FROM OTCD T0 WHERE T0."TcdType" = 'MI')
