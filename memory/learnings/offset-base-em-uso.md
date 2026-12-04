# Base em uso: offset de AbsId, DispOrder e validação

## Offset
- Medir `MAX("AbsId")` de TCD2, TCD3 e TCD5 **na base de destino** antes de gerar. Os três contadores são independentes.
- Gravar em `<OFFSET>` do config, por camada. Offsets são de cada base: nunca copiar entre bases nem projetos.
- Faixa nova = `AbsId` entre `<OFFSET>+1` e `<OFFSET>+N`.
- `TCD3.Tcd2Id` aponta o AbsId **já deslocado** da TCD2, não a posição da linha. Não assumir `TCD3.AbsId = Tcd2Id`:
  com offsets diferentes isso nunca vale. Grade de vigências (`AbsId_TCD2`) deve usar o AbsId deslocado.
- Os geradores atuais numeram a partir de 1 (ver "Em aberto" no `CHANGELOG.md`): em base em uso, aplicar o offset
  ao arquivo gerado ou corrigir o gerador antes de gravar.

## Selecionar a origem pela chave, não pelo número da prioridade
Planilha e base podem numerar prioridades de formas diferentes. Para copiar uma regra, selecionar pela **chave**
(no slot em que a TCD1 a coloca), nunca pelo número da prioridade da planilha. Filtro "qualquer slot = valor"
pega chaves de outro tipo que repetem o valor: usar o slot.

## DispOrder (índice único TCD2: Tcd1Id, DispOrder)
- `DispOrder` ausente = AbsId só é seguro em base zerada. Em base em uso, levar `DispOrder` explícito.
- Copiar DispOrder de outra base colide. Deslocar por `max + 1` de cada prioridade, mantendo o espaçamento relativo da planilha.
- Conferir DispOrder duplicado por (Tcd1Id, DispOrder) antes de gravar.

## Validação: pré e pós
- Separar no arquivo os esperados **pré-INSERT** dos **pós-INSERT**. Esperado pré-INSERT vira falso erro depois de gravar.
- Esperado pós = linha de base + linhas novas.
- Conferir a faixa nova e o residual acima do offset (deve ser 0 antes de gravar).

## Soma de controle por parte
- Do arquivo gerado, calcular contagem, soma de chaves e soma de UsageCode (TCD5) de cada parte.
- Depois de colar, comparar com a grade. Vale por parte, não só pelo total.

## Limpeza
- Nunca usar script que apaga a determinação inteira (todo o tipo MI).
- Modelo: `templates/sql/TCD5_LIMPAR_FAIXA.sql` (conferir o COUNT antes; DELETE só com confirmação humana).
- Relançar só por faixa (`<FAIXA_INI>`..`<FAIXA_FIM>`), com residual acima do offset = 0 antes de gravar de novo (AbsId é único).
