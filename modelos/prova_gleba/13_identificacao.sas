/* =====================================================================
   Etapa 13 - a identificacao da operacao (provas 0.6.4 e 0.6.5)

   O analista quer ver no topo: o numero unico, a operacao (COP, ou XER com
   o prefixo da agencia) e a dependencia, prefixo e nome.

   0.6.4 achou, pelo catalogo:
   - CDL_RRL tem SG_SIS_CDU_CDL (sistema condutor da cedula) e dois
     prefixos, CD_PRF_OGNL_CDU (original) e CD_PRF_ATU_CDU (atual);
   - CTR_OPR tem CD_PRF_DEPE_CDU, CD_PRF_DEPE_NEGR e CD_PRF_DEPE_EXEC;
   - DSCL_OPR tem NR_OPR (a etapa 7 passa a traze-lo);
   - nomes de dependencia em DB2MST.TAB_DEPE_CFMD_BCRO (NM_DEPE) e
     DB2MST.PTAT (NM_RDZ_PTAT).
   A busca pelo catalogo inteiro levou 1 min 50 s: saiu. Agora o catalogo
   so e lido pelo nome da tabela (indice), e em segundos.

   prova_cat_ident  todas as colunas das tabelas da operacao e das duas de
                    dependencia (so nomes, nenhum dado).
   prova_cdl_tudo   a cedula inteira (CDL_RRL.*).
   prova_opr_bc_tudo a operacao no Bacen inteira (OPR_NO_BC.*).
   prova_depe       prefixo e nome, de cada uma das duas tabelas de
                    dependencia, para os prefixos das linhas da operacao.
   ===================================================================== */

%macro prova_depe_de(tab, col_nome);
    /* Le o nome da dependencia numa tabela, pela primeira coluna CD_PRF... */
    %local col_prf;
    %let col_prf=;
    proc sql noprint outobs=1;
        select NAME into :col_prf trimmed
          from work.prova_cat_ident
         where cats(TBCREATOR, ".", TBNAME) = "&tab"
           and NAME like "CD^_PRF%" escape "^"
         order by COLNO;
    quit;
    %if %length(&col_prf) = 0 %then %do;
        %put NOTE: &tab sem coluna CD_PRF no catalogo.;
        %return;
    %end;

    proc sql;
        connect using DB2COP;
        create table work.prova_depe_1 as
        select * from connection to DB2COP (
            select &col_prf as PRF, &col_nome as NM_DEPE
              from &tab
             where &col_prf in (&prefixos)
              with ur
        );
        disconnect from DB2COP;
    quit;

    data work.prova_depe_1;
        length ORIGEM $60;
        set work.prova_depe_1;
        ORIGEM = "&tab..&col_nome";
    run;

    proc append base=work.prova_depe data=work.prova_depe_1 force; run;
%mend prova_depe_de;

%macro prova_ident;

    %local lista prefixos n i;

    proc sql;
        connect using DB2COP;

        create table work.prova_cat_ident as
        select * from connection to DB2COP (
            select c.TBCREATOR, c.TBNAME, c.NAME, c.COLTYPE, c.LENGTH, c.COLNO
              from SYSIBM.SYSCOLUMNS c
             where (c.TBCREATOR = 'DB2RCO' and c.TBNAME in ('CDL_RRL', 'OPR_NO_BC'))
                or (c.TBCREATOR = 'DB2COP' and c.TBNAME in ('DSCL_OPR', 'TCOP100'))
                or (c.TBCREATOR = 'DB2OPR' and c.TBNAME = 'CTR_OPR')
                or (c.TBCREATOR = 'DB2MST' and c.TBNAME in ('TAB_DEPE_CFMD_BCRO', 'PTAT'))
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

    /* Os prefixos: toda coluna numerica CD_PRF... das linhas da operacao. */
    %let n=0;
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
    %let prefixos=;
    proc sql noprint;
        select distinct put(PRF, 8. -l) into :prefixos separated by ", "
          from work.prova_prf;
    quit;

    %if %length(%superq(prefixos)) = 0 %then %return;

    %if %sysfunc(exist(work.prova_depe)) %then %do;
        proc delete data=work.prova_depe; run;
    %end;
    %prova_depe_de(DB2MST.TAB_DEPE_CFMD_BCRO, NM_DEPE);
    %prova_depe_de(DB2MST.PTAT, NM_RDZ_PTAT);

%mend prova_ident;

%prova_ident;
