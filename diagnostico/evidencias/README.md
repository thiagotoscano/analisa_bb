# Evidências

Capturas de tela que motivaram uma decisão de código, guardadas porque a
decisão fica difícil de justificar sem elas.

## Atributos ocultos no SAS (DBeaver, Oracle)

Três telas do DBeaver sobre `ORASIG.CAR_ORG_EXNO`, a tabela do CAR:

1. **Colunas com tipo** — as 14 colunas da tabela. A quinta, `OG_CAR`, é
   `MDSYS.SDO_GEOMETRY`, e aparece expandida em `SDO_GTYPE`, `SDO_SRID`,
   `SDO_POINT` (com `X`, `Y`, `Z`), `SDO_ELEM_INFO` e `SDO_ORDINATES`.
2. **Dados** — as mesmas colunas com conteúdo, mostrando que o dado existe
   e é legível fora do SAS.
3. **Árvore do objeto** — a lista compacta das 14 colunas.

O que elas provam: a tabela tem colunas que **não aparecem no SAS**. O
SAS/ACCESS não representa tipo de objeto definido pelo usuário e omite a
coluna — sem erro, sem nota no log. O sintoma é uma ausência, e ausência
não chama atenção: quem olha só pela lista do `PROC CONTENTS` conclui que
o dado não existe.

É por isso que existe [nucleo/oracle.py](../../nucleo/oracle.py), que
pergunta ao catálogo do próprio Oracle (`ALL_TAB_COLUMNS`) em vez de
perguntar ao SAS, e marca na tela o que não atravessa — com a expressão
de pass-through que resolve, a mesma do modelo
[consulta_car](../../modelos/consulta_car/01_versoes_car.sas).
