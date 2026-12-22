/* =====================================================================
   Etapa 7 - a desclassificacao (bloco 0.3)

   DB2COP.DSCL_OPR liga-se a cedula por NR_CAD_CDL_RRL. As colunas vieram
   da primeira execucao desta prova. DB2COP.OPR_RRL_DSCF, citada no
   dicionario, nao existe nesse schema.

   O motivo vem em codigo (CD_MTV_DSCL_OPR); o texto sai de nucleo/dominios.py.
   0.6.5: NR_OPR e NR_PRPT, o numero da operacao e da proposta no COP. Nos
   casos 1, 2 e 7 o TCOP183 nao trouxe a operacao.
   ===================================================================== */

%macro prova_dscl;

    %local lista;

    %if not %sysfunc(exist(work.prova_cdl)) %then %do;
        %put NOTE: Sem cedula, nao ha como procurar a desclassificacao.;
        %return;
    %end;

    proc sql noprint;
        select distinct CDL_TXT into :lista separated by ", "
          from work.prova_cdl;
    quit;

    %if %length(%superq(lista)) = 0 %then %return;

    proc sql;
        connect using DB2COP;

        create table work.prova_dscl as
        select * from connection to DB2COP (
            select
                DIGITS(D.NR_CAD_CDL_RRL) as CDL_TXT,
                D.NR_DSCL_OPR,
                D.NR_OPR,
                D.NR_PRPT,
                D.CD_TIP_DSCL_OPR,
                D.DT_DSCL_OPR,
                D.CD_MTV_DSCL_OPR,
                D.CD_EST_DSCL_OPR,
                D.DT_ALT_DSCL_OPR
              from DB2COP.DSCL_OPR D
             where D.NR_CAD_CDL_RRL in (&lista)
              with ur
        );

        disconnect from DB2COP;
    quit;

%mend prova_dscl;

%prova_dscl;
