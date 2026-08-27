# Captura de dados para laudos Audit

Conversão do projeto Enterprise Guide `audit_captura_dados.egp` para modelo
parametrizado.

## Como a conversão foi feita

O SQL não foi transcrito do construtor visual: foi extraído das cláusulas
`PROC SQL` que aparecem nos **logs de execução** gravados dentro do `.egp`.
O log registra o que o SAS realmente recebeu, já com os aliases resolvidos,
o que elimina a interpretação do que a tela do Query Builder queria dizer.

As 18 queries viraram 6 etapas porque a maioria era refinamento incremental
da anterior — sintoma normal de construção iterativa numa ferramenta visual,
não regra de negócio.

| Etapa | Queries do EG que substitui | Saída |
|---|---|---|
| `01_dimensoes` | 4 code tasks de domínio | tabelas de apoio |
| `02_base` | Query Builder (raiz) + QB9 | `base_proposta` |
| `03_imovel_car` | QB1, QB2, QB3, QB4 | `audit_imovel_car` |
| `04_itens` | QB5, QB6, QB7, QB8, QB12, QB13 | `audit_itens` |
| `05_atni` | QB14, QB15, QB16, QB17 | `audit_dados_atni` |
| `06_glebas` | QB1-Copy | `audit_glebas` |

## Critério de aceite

O bloco `referencia:` no `modelo.yaml` traz as contagens da última execução
registrada nos logs, com 47 operações de entrada:

| Saída | Linhas |
|---|---|
| `audit_itens` | 77 |
| `audit_dados_atni` | 47 |
| `audit_imovel_car` | 47 |
| `audit_glebas` | 47 |

A tela compara automaticamente e avisa quando diverge. Comparação byte a
byte não faz sentido — ordenação e formato podem diferir. Contagem e
conjunto de chaves, sim.

> A entrada de referência foram **47 operações**, lidas de
> `RESULTS.NR_UNCO_OPR`. A planilha `NR_UNCO_OPR.xlsx` que está na pasta do
> projeto tem só 1 operação — é uma entrada diferente, posterior ou de
> teste. Para reproduzir a referência, use o dataset, não a planilha.

## Decisões que alteram o comportamento original

**Produto cartesiano removido (etapa 2).** A query raiz tinha
`WORK.QUERY_FOR_PROPOSTAS_0001` no `FROM` sem condição de junção e sem
nenhuma coluna selecionada. Com `SELECT DISTINCT` o efeito normalmente se
anula, mas se essa tabela ficasse vazia o resultado inteiro viraria zero
linhas, sem erro no log. Foi removido. O parâmetro `propostas` existe para
o caso de a intenção ter sido filtrar — aí volta como junção explícita.

**Filtro movido para o `ON` (etapa 5).** `CD_TIP_END = 1` estava no `WHERE`
de um `LEFT JOIN`, o que na prática o tornava `INNER JOIN`. Movido para o
`ON`, preservando o `LEFT`. Se descartar técnico sem endereço tipo 1 era
mesmo a intenção, troque para `INNER` — explicitamente.

**Librefs temporários resolvidos.** `TMP00003` e `TMP00005` eram apelidos
gerados pelo Enterprise Guide. São `RESULTS` e `SIAGRO`.

## O que não foi convertido

O ramo de coordenadas e polígonos WKT — `FINAL_COORDENADAS`,
`GLEBAS_LAT_LONG_WKT`, `GLEBAS_WKT_FINAL` e as duas tasks de montagem de
polígono.

Na última execução registrada esse ramo inteiro produziu **zero linhas**, e
o `GLEBAS_WKT_FINAL.csv` exportado saiu vazio. Sem resultado de referência,
converter seria reescrever no escuro.

O ponto onde zera é identificável: `GLEBAS_SANEADAS` usa `INNER JOIN` com
`DB2COP.LCZC_GEO_EPRD_OBJ` por `NRO_PROP = NR_OBJ_NEG_CRD` e não casa
nenhuma linha para essas propostas — a versão `LEFT JOIN` da mesma junção,
que virou `06_glebas.sas`, devolve 47 linhas com as colunas do lado direito
nulas. Dali a lista de ids nasce vazia e propaga zero pelo resto do ramo.

Investigar isso é pré-requisito para converter o trecho.

## Fontes

`RESULTS.TCOP183_TXT`, `SIAGRO.DIM_CD_MUN_BC` e sete schemas DB2:
`DB2COP`, `DB2MCI`, `DB2MCO`, `DB2ARG`, `DB2GST`, `DB2OPR`, `DB2RCO`.

Confirme o acesso com `python diagnostico/libnames_audit.py` antes da
primeira execução.
