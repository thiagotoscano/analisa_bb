/* =====================================================================
   Etapa 13 - a identificacao da operacao (prova 0.6.4)

   O analista quer ver no topo: o numero unico, a operacao (COP, ou XER com
   o prefixo da agencia) e a dependencia, prefixo e nome. O numero da
   operacao e o sistema ja vem da etapa 1 (TCOP183_TXT: NRO_OPER,
   SG_SIS_OGM) e da etapa 3 (OPR_NO_BC: NR_OPR). O prefixo, nao.

   prova_cat_ident  so o catalogo do DB2, nenhum dado de cliente: todas as
                    colunas das tabelas da operacao (CDL_RRL, OPR_NO_BC,
                    DSCL_OPR, CTR_OPR, TCOP100) e as tabelas com nome de
                    dependencia (NM_...DEPE...) e prefixo (CD_PRF...).
   prova_cdl_tudo   a cedula inteira (CDL_RRL.*), para achar o prefixo.
   prova_opr_bc_tudo a operacao no Bacen inteira (OPR_NO_BC.*).
   prova_depe       prefixo e nome da dependencia, se o catalogo achou a
                    tabela e alguma das linhas acima tem coluna CD_PRF...

   Tudo pelo DB2COP: as libraries DB2 sao o mesmo banco (bdb2p04), e o
   nome de tabela vai qualificado pelo schema.
   ===================================================================== */

%macro prova_ident;

    %local lista prefixos tab col_prf col_nome i n ds col;

    proc sql;
        connect using DB2COP;

        create table work.prova_cat_ident as
        select * from connection to DB2COP (
            select c.TBCREATOR, c.TBNAME, c.NAME, c.COLTYPE, c.LENGTH, c.COLNO
              from SYSIBM.SYSCOLUMNS c
             where (c.TBCREATOR = 'DB2RCO' and c.TBNAME in ('CDL_RRL', 'OPR_NO_BC'))
                or (c.TBCREATOR = 'DB2COP' and c.TBNAME in ('DSCL_OPR', 'TCOP100'))
                or (c.TBCREATOR = 'DB2OPR' and c.TBNAME = 'CTR_OPR')
                or (c.TBCREATOR in ('DB2MST', 'DB2GST', 'DB2ANC', 'DB2COP', 'DB2UOR')
                    and (c.NAME like 'NM%DEPE%' or c.NAME like 'NM_RDZ%')
                    and exists (select 1 from SYSIBM.SYSCOLUMNS k
                                 where k.TBCREATOR = c.TBCREATOR
                                   and k.TBNAME = c.TBNAME
                                   and k.NAME like 'CD_PRF%'))
             order by c.TBCREATOR, c.TBNAME, c.COLNO
              with ur
        );

        disconnect from DB2COP;
    quit;

    proc sql noprint;
        select distinct compress(NR_UNCO_OPR, , "kd")
          into :lista separated by ", "
          from work.p_operacoes
         where verify(compress(NR_UNCO_OPR, , "kd"), "0 ") > 0;
    quit;

    %if %length(%superq(lista)) = 0 %then %return;

    proc sql;
        connect using DB2RCO;

        create table work.prova_cdl_tudo as
        select * from connection to DB2RCO (
            select DIGITS(C.NR_UNCO_OPR) as OPR_TXT, C.*
              from DB2RCO.CDL_RRL C
             where C.NR_UNCO_OPR in (&lista)
              with ur
        );

        create table work.prova_opr_bc_tudo as
        select * from connection to DB2RCO (
            select DIGITS(O.NR_UNCO_OPR) as OPR_TXT, O.*
              from DB2RCO.OPR_NO_BC O
             where O.NR_UNCO_OPR in (&lista)
              with ur
        );

        disconnect from DB2RCO;
    quit;

    /* Os prefixos: toda coluna CD_PRF... das linhas da operacao. */
    %let prefixos=;
    proc sql noprint;
        select count(*) into :n trimmed
          from dictionary.columns
         where libname = "WORK"
           and memname in ("PROVA_CDL_TUDO", "PROVA_OPR_BC_TUDO", "PROVA_CTR")
           and upcase(name) like "CD^_PRF%" escape "^"
           and type = "num";
    quit;
    %if &n = 0 %then %do;
        %put NOTE: Nenhuma coluna CD_PRF numerica nas linhas da operacao.;
        %return;
    %end;
    proc sql noprint;
        select memname, name into :ds1-:ds&n, :col1-:col&n
          from dictionary.columns
         where libname = "WORK"
           and memname in ("PROVA_CDL_TUDO", "PROVA_OPR_BC_TUDO", "PROVA_CTR")
           and upcase(name) like "CD^_PRF%" escape "^"
           and type = "num";
    quit;

    data work.prova_prf;
        length PRF 8;
        stop;
    run;
    %do i = 1 %to &n;
        proc sql;
            insert into work.prova_prf
            select distinct &&col&i from work.&&ds&i where &&col&i > 0;
        quit;
    %end;
    proc sql noprint;
        select distinct put(PRF, 8. -l) into :prefixos separated by ", "
          from work.prova_prf;
    quit;

    %if %length(%superq(prefixos)) = 0 %then %return;

    /* A tabela de dependencias: a primeira do catalogo com nome e prefixo,
       preferindo o MST, dono do cadastro de dependencias. */
    %let tab=;
    proc sql noprint outobs=1;
        select cats(c.TBCREATOR, ".", c.TBNAME), c.NAME,
               (select min(k.NAME) from work.prova_cat_ident k
                 where k.TBCREATOR = c.TBCREATOR and k.TBNAME = c.TBNAME
                   and k.NAME like "CD^_PRF%" escape "^")
          into :tab trimmed, :col_nome trimmed, :col_prf trimmed
          from work.prova_cat_ident c
         where c.NAME like "NM%DEPE%" or c.NAME like "NM^_RDZ%" escape "^"
         order by (c.TBCREATOR ne "DB2MST"), c.TBNAME, c.COLNO;
    quit;

    %if %length(&tab) = 0 or %length(&col_prf) = 0 %then %do;
        %put NOTE: O catalogo nao achou a tabela de dependencias.;
        %return;
    %end;
    %put NOTE: Dependencias em &tab (&col_prf, &col_nome).;

    proc sql;
        connect using DB2COP;

        create table work.prova_depe as
        select * from connection to DB2COP (
            select &col_prf as PRF, &col_nome as NM_DEPE
              from &tab
             where &col_prf in (&prefixos)
              with ur
        );

        disconnect from DB2COP;
    quit;

    data work.prova_depe;
        length ORIGEM $60;
        set work.prova_depe;
        ORIGEM = "&tab..&col_nome";
    run;

%mend prova_ident;

%prova_ident;
