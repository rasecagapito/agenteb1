# Identidade funcional

AbsId é local. Entre TST/PRD e entre projetos: prioridade + KeyFld valores + EfctFrom + UsageCode.
CardCode/BPLId de outro SAP (mesmo código) pode ser outra empresa. Não reutilizar.
Lookups (OBNI.ID, OUSG.ID, OSTC.Code, BPLId, CardCode, ItmsGrpCod) são da base de destino. Mapear por nome e chave
de negócio (ex.: CNPJ + função), nunca por código numérico herdado de outra base.
