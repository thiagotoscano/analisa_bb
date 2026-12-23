# Captura de dados para laudos Audit

Conversão do projeto Enterprise Guide `audit_captura_dados_atualizado.egp`
para modelo parametrizado. A versão 1.0.0 veio do `audit_captura_dados.egp`
de junho; a 2.0.0 segue o atualizado (28/08/2026) e lê o DB2 de outro jeito.

## O SQL original

[original/egp_atualizado.sas](original/egp_atualizado.sas) tem o SQL que o
Enterprise Guide rodou, tarefa por tarefa, na ordem e com o tempo de cada uma.
Ele saiu dos **logs de execução** gravados dentro do `.egp`, e não das telas do
Query Builder: o log registra o que o SAS recebeu de fato, com os aliases já
resolvidos. É só para leitura. Ficou de fora:

- as senhas;
- o caminho e a chave de quem rodou;
- o programa de libnames pessoal;
- o código de serviço do EG.

O `.egp` em si não entra no Git (`.gitignore`): ele guarda a senha do Oracle em
texto aberto, no GerarGlebas, e senhas de bibliotecas em comentários.

## Por que o .egp leva 2 h 29 min

| Tarefa do .egp | Junta a WORK com | Tempo |
|---|---|---|
| Query Builder 15 | `DB2MCI.END_CLI` | 65 min 27 s |
| Query Builder 13 | `DB2OPR.CTR_OPR` | 42 min 54 s |
| Query Builder 12 | `DB2MCI.CLIENTE` (técnico) | 13 min 18 s |
| Query Builder 8 | `DB2MCI.CLIENTE` (mutuário) | 12 min 09 s |
| Query Builder 5 | `DB2COP.TCOP117` | 11 min 07 s |
| as outras 22 | | 4 min 10 s |

Numa junção entre uma tabela da WORK e uma do DB2 pela library, o SAS não
consegue mandar a junção para o banco. Ele traz a tabela do DB2 inteira e junta
do lado de cá. Para 24 operações, foram milhões de linhas de cliente, endereço e
contrato.

## O que a 2.0.0 muda

**Leitura só nas chaves da lista.** As tabelas grandes vão por SQL direto
(`connect using`), com a lista de chaves no `IN`. O DB2 devolve só as linhas das
operações pedidas. É o mesmo jeito da prova da gleba, que roda em poucos minutos.
As macros ficam na etapa 1:

- `%audit_chaves` monta a lista;
- `%audit_em_lotes` roda a consulta em lotes de 500 chaves (900 no Oracle).

Tabelas lidas assim: `TCOP117`, `TCOP142`, `LCZC_GEO_EPRD_OBJ`, `CLIENTE`
(mutuário e técnico numa leitura só), `IMOVEL_RURAL`, `BEM`, `CTR_OPR`, `END_CLI`
e `EXEC` com `REG_PFSL_EXEC` (juntas no próprio DB2). As de domínio (`TMCO*`,
`MUN`, `DIM_CD_MUN_BC`) são pequenas e seguem pela library. No `.egp` elas
levavam 0 s.

**Etapa 7, a gleba no Oracle.** Vem do GerarGlebas, que o `.egp` de junho não
tinha. Traz, por utilização:

- a gleba, com nome, área e SRID;
- o WKT, em oito fatias de 4.000 caracteres;
- o controle ENCONTRADA / NAO_ENCONTRADA / MULTIPLAS_GLEBAS.

Diferenças em relação ao GerarGlebas:

- a lista vem da etapa 6, e não de um arquivo texto no servidor;
- a conexão é a library ORASIG, e não usuário e senha escritos no programa;
- não há checkpoint em pasta permanente;
- o espaço no fim de uma fatia é preservado. O `cats` do original o apagava,
  e uma fatia que terminasse num espaço grudava dois números da coordenada.

O WKT acima de 32.000 caracteres sai cortado e marcado em `WKT_CORTADO`. A
geometria inteira vem pela prova da gleba (`modelos/prova_gleba/12_geometrias.sas`).

**Número único em texto.** O `.egp` juntava o `CTR_OPR` pelo `NRO_UNIC_OPR`
numérico. Com 17 dígitos, o número passa de 2^53 e perde o final. Aqui a junção
é por `DIGITS(NR_UNCO_CTR_OPR)` contra o `NR_UNCO_OPR` em texto.

**Colunas a mais.** `audit_imovel_car` traz `NOM_IMOV` (nome do imóvel na
proposta, `TCOP142`), além do `NOM` do cadastro do MCI.

| Etapa | Queries do EG que substitui | Saída |
|---|---|---|
| `01_dimensoes` | 4 code tasks de domínio | tabelas de apoio e as macros |
| `02_base` | Query Builder (raiz) + QB9 | `base_proposta` |
| `03_imovel_car` | QB1, QB2, QB3, QB4 | `audit_imovel_car` |
| `04_itens` | QB5, QB6, QB7, QB8, QB12, QB13 | `audit_itens` |
| `05_atni` | QB14, QB15, QB16, QB17 | `audit_dados_atni` |
| `06_glebas` | QB1 - Copy (e QB1 - Copy - Copy) | `audit_glebas` |
| `07_glebas_oracle` | GerarGlebas | `audit_glebas_oracle`, `audit_glebas_controle` |

## Critério de aceite

O bloco `referencia:` do `modelo.yaml` traz as contagens da execução de
28/08/2026, com 24 operações em `RESULTS.NR_UNCO_OPR`:

| Saída | Linhas | No .egp |
|---|---|---|
| `audit_itens` | 24 | `ITENS` |
| `audit_dados_atni` | 1 | `QUERY_FOR_TCOP183_TXT_000A_0002` |
| `audit_imovel_car` | 42 | `QUERY_FOR_TCOP183_TXT_0003` |
| `audit_glebas` | 56 | `GLEBAS` |
| `audit_glebas_controle` | 54 | `CONTROLE_FINAL` |

Só valem para a mesma lista. A planilha `NR_UNCO_OPR.xlsx` que está hoje na pasta
do projeto tem uma operação só: é uma entrada posterior. A tela compara contagem,
não conteúdo; ordenação e formato podem diferir.

## Decisões que alteram o comportamento original

**Produto cartesiano removido (etapa 2).** A query raiz tem a lista de propostas
(`QUERY_FOR_PROPOSTAS`, 55 linhas) no `FROM` sem condição de junção e sem nenhuma
coluna selecionada. Com `SELECT DISTINCT` o efeito se anula, mas se essa tabela
ficasse vazia o resultado inteiro viraria zero linhas, sem erro no log. Foi
removido. O parâmetro `propostas` existe para o caso de a intenção ter sido
filtrar; aí volta como junção explícita.

**Endereço do técnico (etapa 5).** `CD_TIP_END = 1` estava no `WHERE` de um
`LEFT JOIN`, o que na prática o tornava `INNER JOIN`. Aqui o filtro vai na
leitura da `END_CLI`, e a junção segue `LEFT`: o técnico sem endereço tipo 1
fica, com o endereço vazio.

**Librefs temporários resolvidos.** `TMP00004` e `TMP00005` eram apelidos gerados
pelo Enterprise Guide. São `RESULTS` e `SIAGRO`.

## Fontes

- `RESULTS.TCOP183_TXT` e `SIAGRO.DIM_CD_MUN_BC`;
- seis schemas DB2: `DB2COP`, `DB2MCI`, `DB2MCO`, `DB2ARG`, `DB2GST` e `DB2OPR`;
- o Oracle SIGRO, pela library `ORASIG`.

Confirme o acesso ao DB2 com `python diagnostico/libnames_audit.py` antes da
primeira execução. O tipo de cada chave de junção (todas numéricas, menos o
número único) foi medido no servidor e está em `diagnostico/saidas/tipos_chaves.csv`.
