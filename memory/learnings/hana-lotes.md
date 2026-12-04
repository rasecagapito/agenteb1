# HANA lotes

Console recusa script grande (*SQL console content is too large* / 257).
~700 INSERT costuma passar no HANA Studio; milhares não. Fatia 500 (`tcd5.batch_size`).
No gerador de consultas do B1 o limite é menor (~29.748 caracteres): regra de tamanho = **o menor entre 500 e o que
a colagem aceita** (250 tuplas, ~19k caracteres). Detalhe em `gerador-b1-comandos.md`.
Unique constraint AbsId = residual. Limpar só a faixa (ver `offset-base-em-uso.md`). Não pular AbsId.
O gerador B1 repassa DDL/DML ao HANA, um comando por vez; quem grava a carga e por qual ferramenta é combinação com o analista (regra 2 do `AGENTS.md`).
