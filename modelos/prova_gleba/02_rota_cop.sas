/* =====================================================================
   Etapa 2 - caminho A: DB2COP.LCZC_GEO_EPRD_OBJ

   A tabela tem o numero unico da operacao (NR_UNCO_OPR_OBJ), a
   utilizacao (NR_UTZO_GER) e a gleba (CD_OBJ_ESPA_GLBA). A primeira
   consulta procura por ele e nao depende da etapa 1.

   A segunda procura NR_OBJ_NEG_CRD por proposta, contrato e numero
   interno. ORIGEM diz qual chave casou.

   Pass-through com DIGITS: a comparacao acontece no DB2, com o numero
   inteiro. Pela LIBNAME, 17 digitos virariam numerico do SAS e poderiam
   perder o ultimo.

   A lista e separada por virgula E ESPACO. Este DB2 usa virgula decimal,
   e "1,2" sem espaco vira um numero so. A primeira execucao falhou
   assim, com SQL0104N.
   ===================================================================== */

%macro prova_cop;

    %local unicos chaves;

    proc sql noprint;
        select distinct compress(NR_UNCO_OPR, , "kd")
          into :unicos separated by ", "
          from work.p_operacoes
         where verify(compress(NR_UNCO_OPR, , "kd"), "0 ") > 0;
    quit;

    %if %length(%superq(unicos)) = 0 %then %do;
        %put NOTE: Nenhuma operacao valida para procurar no COP.;
        %return;
    %end;

    proc sql;
        connect using DB2COP;

        create table work.prova_cop_unico as
        select * from connection to DB2COP (
            select
                DIGITS(G.NR_UNCO_OPR_OBJ)  as UNCO_TXT,
                DIGITS(G.NR_OBJ_NEG_CRD)   as OBJ_TXT,
                DIGITS(G.NR_UTZO_GER)      as UTZO_TXT,
                DIGITS(G.CD_OBJ_ESPA_GLBA) as GLBA_TXT,
                G.CD_TIP_OBJ_NEG_CRD,
                G.SG_SIS_CDTR,
                G.NR_SEQL_OBJ_NEG,
                G.CD_LCZC_ACT_BC,
                G.NR_TAM_AREA_GLBA,
                G.QT_AREA_N_PLTD,
                G.TS_REG
              from DB2COP.LCZC_GEO_EPRD_OBJ G
             where G.NR_UNCO_OPR_OBJ in (&unicos)
              with ur
        );

        disconnect from DB2COP;
    quit;

    data work.prova_cop;
        length NR_UNCO_OPR $20 ORIGEM $10;
        set work.prova_cop_unico;
        NR_UNCO_OPR = prxchange("s/^0+//", 1, strip(UNCO_TXT));
        ORIGEM = "UNICO_OBJ";
    run;

    %if not %sysfunc(exist(work.prova_chaves)) %then %return;

    proc sql noprint;
        select distinct CHAVE into :chaves separated by ", "
          from work.prova_chaves;
    quit;

    %if %length(%superq(chaves)) = 0 %then %return;

    proc sql;
        connect using DB2COP;

        create table work.prova_cop_bruto as
        select * from connection to DB2COP (
            select
                DIGITS(G.NR_UNCO_OPR_OBJ)  as UNCO_TXT,
                DIGITS(G.NR_OBJ_NEG_CRD)   as OBJ_TXT,
                DIGITS(G.NR_UTZO_GER)      as UTZO_TXT,
                DIGITS(G.CD_OBJ_ESPA_GLBA) as GLBA_TXT,
                G.CD_TIP_OBJ_NEG_CRD,
                G.SG_SIS_CDTR,
                G.NR_SEQL_OBJ_NEG,
                G.CD_LCZC_ACT_BC,
                G.NR_TAM_AREA_GLBA,
                G.QT_AREA_N_PLTD,
                G.TS_REG
              from DB2COP.LCZC_GEO_EPRD_OBJ G
             where G.NR_OBJ_NEG_CRD in (&chaves)
              with ur
        );

        disconnect from DB2COP;

        insert into work.prova_cop
        select c.NR_UNCO_OPR, c.ORIGEM, b.*
          from work.prova_chaves c
         inner join work.prova_cop_bruto b
            on c.CHAVE = prxchange("s/^0+//", 1, strip(b.OBJ_TXT));
    quit;

%mend prova_cop;

%prova_cop;
