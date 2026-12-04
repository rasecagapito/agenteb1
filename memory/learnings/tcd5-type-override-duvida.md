# TCD5: Type, override e linha com dúvida

## Type (L/P/R)
- Antes de afirmar "cópia fiel", conferir a distribuição de `Type` no backup e na origem.
- Linhas sem pai (Tcd3Id vazio) pedem tratamento explícito. Não supor.

## Override de código por linha
- Quando a planilha traz origem errada, o override é registrado pela chave da linha
  (prioridade + valores de chave + utilização), nunca por AbsId.
- Validar que o código existe em OSTC da base de destino antes de gravar.
- Só com aprovação do analista. Fica registrado para o cliente confirmar depois.

## Linha com dúvida
- Dúvida não resolvida: a linha não sobe.
- Entra no relatório final como "não subiu", com o motivo. Não resolver por suposição.
