/* =====================================================================
   Etapa 7 - a gleba de cada utilizacao, no Oracle SIGRO
   ---------------------------------------------------------------------
   Origem: code task "GerarGlebas" do .egp atualizado (19 s para 54
   utilizacoes). E o que o .egp de junho nao tinha.

   O GerarGlebas lia a lista de um arquivo texto numa pasta do servidor
   (audit_glebas.txt), guardava lotes concluidos numa area permanente
   para retomar depois de uma queda e gravava um CSV. Aqui a lista vem da
   etapa 6, os lotes vao pela macro da etapa 1 e o resultado fica na WORK
   para a tela baixar. Com lotes de segundos, a retomada nao compensa a
   pasta permanente que ela exige.

   O que se manteve do GerarGlebas:
     - a conversao SDO_UTIL.TO_WKTGEOMETRY feita UMA vez por gleba, numa
       subconsulta, e so fatiada por fora;
     - oito fatias de 4.000 caracteres (WKT de ate 32.000), juntadas no
       SAS, agora com o espaco protegido (ver o passo de dados abaixo). TAM_WKT e o tamanho no Oracle: quando passa de 32.000, o WKT
       veio cortado, e a geometria inteira sai pela prova da gleba
       (modelos/prova_gleba/12_geometrias.sas, sem teto);
     - lotes de 900 (o IN do Oracle aceita ate 1.000 itens);
     - o controle por utilizacao: ENCONTRADA, NAO_ENCONTRADA ou
       MULTIPLAS_GLEBAS.

   A conexao e a library ORASIG, atribuida pelo ANALISA com a senha
   salva em Configuracoes. O GerarGlebas tinha usuario e senha escritos
   no programa.

   Saidas: work.audit_glebas_oracle (uma linha por gleba de utilizacao)
           work.audit_glebas_controle (uma linha por utilizacao)
   ===================================================================== */

%macro audit_q_glba;
    proc sql;
        connect using ORASIG;
        create table work._audit_lote as
        select * from connection to ORASIG (
            select nr_utzo_ger, sg_sis_utzo_ger, cd_obj_espa, cd_obj_espa_glba,
                   nr_seql_cptd_bnfc, nr_bnfc_srf, nm_glba, tx_dcr_glba,
                   nr_tam_area_glba, cd_umd_area_glba, srid,
                   dbms_lob.getlength(wkt_completo) as tam_wkt,
                   replace(dbms_lob.substr(wkt_completo, 4000, 1), ' ', '_')     as wkt_1,
                   replace(dbms_lob.substr(wkt_completo, 4000, 4001), ' ', '_')  as wkt_2,
                   replace(dbms_lob.substr(wkt_completo, 4000, 8001), ' ', '_')  as wkt_3,
                   replace(dbms_lob.substr(wkt_completo, 4000, 12001), ' ', '_') as wkt_4,
                   replace(dbms_lob.substr(wkt_completo, 4000, 16001), ' ', '_') as wkt_5,
                   replace(dbms_lob.substr(wkt_completo, 4000, 20001), ' ', '_') as wkt_6,
                   replace(dbms_lob.substr(wkt_completo, 4000, 24001), ' ', '_') as wkt_7,
                   replace(dbms_lob.substr(wkt_completo, 4000, 28001), ' ', '_') as wkt_8
              from (
                select trim(utz.nr_utzo_ger)                   as nr_utzo_ger,
                       utz.sg_sis_utzo_ger                     as sg_sis_utzo_ger,
                       utz.cd_obj_espa                         as cd_obj_espa,
                       glba.cd_obj_espa_glba                   as cd_obj_espa_glba,
                       glba.nr_seql_cptd_bnfc                  as nr_seql_cptd_bnfc,
                       glba.nr_bnfc_srf                        as nr_bnfc_srf,
                       glba.nm_glba                            as nm_glba,
                       glba.tx_dcr_glba                        as tx_dcr_glba,
                       glba.nr_tam_area_glba                   as nr_tam_area_glba,
                       glba.cd_umd_area_glba                   as cd_umd_area_glba,
                       glba.gem_dois_dim_obj_espa.sdo_srid     as srid,
                       sdo_util.to_wktgeometry(glba.gem_dois_dim_obj_espa) as wkt_completo
                  from orasig.utzo_ger_obj_neg_crd utz
                 inner join orasig.obj_espa_cptd_glba glba
                    on utz.cd_obj_espa = glba.cd_obj_espa_glba
                 where trim(utz.nr_utzo_ger) in (&audit_lista)
                   and glba.gem_dois_dim_obj_espa is not null
              )
        );
        disconnect from ORASIG;
    quit;
%mend audit_q_glba;

%audit_chaves(saida=audit_k_utzo, de=work.audit_glebas, coluna=CD_IDFC_LCZC_UTZD);
%audit_em_lotes(chaves=audit_k_utzo, consulta=audit_q_glba, saida=audit_glba_bruto,
                lote=900, aspas=1);

data work.audit_glebas_oracle;
    length WKT $32767;
    set work.audit_glba_bruto;
    NR_UTZO_GER = strip(NR_UTZO_GER);
    /* o Oracle trocou espaco por "_" (o WKT nao usa "_"): cats apaga o
       espaco do fim de cada fatia, e a fatia que terminasse num espaco
       grudaria dois numeros. O GerarGlebas tinha esse risco. */
    WKT = translate(cats(of wkt_1-wkt_8), " ", "_");
    WKT_CORTADO = (tam_wkt > 32000);
    drop wkt_1-wkt_8;
run;

proc sql;
    create table work.audit_glebas_controle as
    select lista.CHAVE as NR_UTZO_GER length=30,
           count(g.cd_obj_espa_glba)          as QUANTIDADE_REGISTROS,
           count(distinct g.cd_obj_espa_glba) as QUANTIDADE_GLEBAS,
           case
               when count(g.cd_obj_espa_glba) = 0          then 'NAO_ENCONTRADA'
               when count(distinct g.cd_obj_espa_glba) > 1 then 'MULTIPLAS_GLEBAS'
               else 'ENCONTRADA'
           end as SITUACAO length=20
      from work.audit_k_utzo as lista
      left join work.audit_glebas_oracle as g
        on lista.CHAVE = strip(g.NR_UTZO_GER)
     group by lista.CHAVE
     order by lista.CHAVE;
quit;
