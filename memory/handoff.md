# Handoff — estado vivo
> Lê primeiro. Sem projeto.nome → não inventar cliente.

## Sessão
- IA: Claude · Quando: 2026-12-05

## Projeto
- nome: nenhum (mestre entre cargas)
- camada: —

## Narrativa
- Feito: v1.8.0 — geradores detectam `TcdId` e aplicam offset de AbsId/DispOrder; Q22/Q27/Q29 contam só a faixa da carga; AbsId não é igual entre camadas (ligação pela grade); teste ponta a ponta sem HANA; linha de instalação do plugin no README. v1.7.0 — decisões D3 do exportador (KeyFld pelo Q02, UsageCode com descrição HANA-first, JSON em mapa) e LICENSE MIT. v1.6.0 — empacotamento de plugin (.claude-plugin, 8 skills em skills/, testes de versão). v1.5.0 — exportador canônico (scripts/exportar_canonico.py). v1.4.0 — learnings de carga em base em uso (gerador B1, backup, offset, TcdId, override), limpeza por faixa, reconciliação de numeração com outra linha de trabalho que também usou 1.3.0. Antes, v1.2.1 — Q27 e validacao.md alinhados a N vigências (o rodapé ainda dizia abertos = total = COUNT TCD2). Antes, v1.2.0: TCD3 com N vigências por TCD2 (TCD3_CARGA.xlsx) e validação de sobreposição; grades numeradas exportadas para a camada seguinte. Antes, v1.1.0: TCD3 alinhada ao filtro da TCD2 (bug que só quebrava no Q27), TCD3 de produção, lotes nas três camadas, tests/ em unittest. Antes: v1.0.0. Privacidade fechada (regra 11, sem casos por cliente). Versionamento: VERSION + CHANGELOG + tag por carga (regra 12). Esqueleto do repo de carga em templates/projeto/.
- Decidido: cada carga roda numa tag fixa (projeto.mestre_versao) e grava history no próprio repo. Só método e lição anônima entram aqui.
- Gotchas: não copiar SQL/AbsId/OBNI entre cargas; não gravar nome de cliente em nenhum arquivo daqui.
- Em aberto (código): templates de limpeza (`TCD5_LIMPAR*.sql`, `TCD3_LIMPAR_TAXCODE.sql`) não foram revistos para `TcdId` ausente na v1.8.0.
- Em aberto: montar TCD2_CARGA/TCD5_CARGA a partir da planilha fiscal continua manual — automatizar exige uma planilha real em mãos (candidato a versão futura, com planilha real em mãos).
- Próxima intenção: próxima carga copia templates/projeto/, preenche nome + mestre_versao, segue carga.md.
