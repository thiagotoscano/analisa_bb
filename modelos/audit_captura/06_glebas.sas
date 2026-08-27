/* =====================================================================
   Etapa 6 - glebas
   ---------------------------------------------------------------------
   Origem: task "Query Builder 1 - Copy" do .egp (WORK.glebas).

   ESCOPO REDUZIDO, DE PROPOSITO
   O ramo de coordenadas e poligonos WKT do projeto original NAO foi
   convertido. Ele depende de:

     - um passthrough explicito ao DB2 lendo CDNA_LCZC_DTNC_MSG e
       LCZC_EPRD_DTNC_MSG em lotes, com a lista de ids interpolada em
       &LISTA_IDS;
     - duas tasks de montagem de poligono a partir de vertices.

   Na ultima execucao registrada no .egp esse ramo inteiro produziu ZERO
   linhas: GLEBAS_SANEADAS 0, IDS_BRUTOS 0, GLEBAS_LAT_LONG_WKT 0. Ou
   seja, o GLEBAS_WKT_FINAL.csv gerado saiu vazio.

   Converter esse trecho agora seria reescrever a partir de um resultado
   vazio, sem nenhuma referencia para comparar. Antes de converter e
   preciso descobrir por que zerou - o candidato mais provavel e que o
   INNER JOIN de GLEBAS_SANEADAS com LCZC_GEO_EPRD_OBJ nao casa por
   NRO_PROP = NR_OBJ_NEG_CRD para essas propostas, o que faria a lista
   de ids nascer vazia e propagar zero por todo o resto.

   O que esta convertido aqui e a versao com LEFT JOIN, que no original
   produzia linhas e alimentava audit_glebas.xlsx.

   Saida: work.audit_glebas
   ===================================================================== */

proc sql;
    create table work.audit_glebas as
    select distinct
        t1.NR_UNCO_OPR,
        t1.NRO_PROP,
        t2.NR_SEQL_OBJ_NEG,
        t2.NR_UTZO_GER as CD_IDFC_LCZC_UTZD
      from WORK.base_proposta t1
      left join DB2COP.LCZC_GEO_EPRD_OBJ t2
        on t1.NRO_PROP = t2.NR_OBJ_NEG_CRD;
quit;
