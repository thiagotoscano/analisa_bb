/* =====================================================================
   Etapa 11 - as mensagens do RCO de cada operacao, em ordem

   A operacao pode ser alterada no Sicor depois da contratacao. No caso 6
   a agencia trocou o CAR e a gleba depois da defesa, e PRT_BEM passou a
   guardar o CAR novo. O da contratacao fica na mensagem de inclusao.

   prova_msg      as mensagens da cedula: tipo (COR0005 e outros), estado,
                  indicador de inclusao. O numero da mensagem comeca pela
                  data e hora (AAAAMMDDHHMM), e a ordem sai dele.
   prova_prt_msg  o proprietario do imovel por mensagem, com o NR_CAR, pela
                  cedula. Na 0.5.0 veio vazia, embora a tabela tenha
                  NR_CAD_CDL_RRL.

   0.5.1 - por que veio vazia:
   prova_msg_cat  so catalogo: colunas de PRT_BEM_RLCD_MSG, PRT_BEM e MSG,
                  com o numero de linhas estimado (CARDF) de cada tabela.
   prova_prt_tam  contagem e faixa de NR_CAD_CDL_RRL nas duas tabelas do
                  proprietario. Diz se a tabela tem linhas e se as cedulas
                  da prova caberiam nela.
   prova_prt_cod  linhas de PRT_BEM_RLCD_MSG pelo CD_MSG das mensagens, se
                  a tabela tiver a coluna CD_MSG.
   prova_prt_car  linhas de PRT_BEM_RLCD_MSG pelo NR_CAR: o da operacao hoje
                  (PRT_BEM) e os do gabarito, com e sem hifen.

   0.5.2:
   prova_tip_est  o dominio TIP_EST_MSG: o texto de cada CD_EST_MSG. Os
                  casos 3 e 4 tem COR0005 com estado 5 e um terceiro CAR.

   0.5.3:
   prova_prt_bem  o CAR da operacao hoje (PRT_BEM.NR_CAR), pela cedula. Diz
                  se uma alteracao respondida (estado 5) valeu: no caso 6
                  o CAR novo ficou; nos casos 3 e 4, nao.

   As tres consultas de linhas trazem todas as colunas (P.*). O relatorio
   descobre qual coluna casa com os numeros das mensagens.

   A gleba por mensagem ja vem da etapa 3 (prova_rco, com CD_MSG).
   ===================================================================== */

%macro prova_mensagens;

    %local lista cars tem_cd_msg;

    proc sql noprint;
        select distinct compress(NR_UNCO_OPR, , "kd")
          into :lista separated by ", "
          from work.p_operacoes
         where verify(compress(NR_UNCO_OPR, , "kd"), "0 ") > 0;
    quit;

    %if %length(%superq(lista)) = 0 %then %do;
        %put NOTE: Nenhuma operacao valida para procurar mensagens.;
        %return;
    %end;

    /* Os CARs do gabarito, com e sem hifen. Os de PRT_BEM entram pela
       subconsulta, sem passar pelo SAS. */
    %let cars=;
    %if %sysfunc(exist(work.p_cars)) %then %do;
        proc sql noprint;
            select distinct cats("'", upcase(strip(V)), "'")
              into :cars separated by ", "
              from (select strip(CD_CAR) as V from work.p_cars
                    union
                    select compress(CD_CAR, "-") as V from work.p_cars)
             where prxmatch("/^[A-Za-z0-9-]+$/", strip(V)) > 0;
        quit;
    %end;

    proc sql;
        connect using DB2RCO;

        create table work.prova_msg as
        select * from connection to DB2RCO (
            select
                DIGITS(C.NR_UNCO_OPR) as OPR_TXT,
                B.CD_MSG,
                B.CD_TIP_MSG,
                B.CD_EST_MSG,
                B.IN_MSG_INCL,
                B.TS_INCL,
                B.DT_MVT_BC,
                B.CD_MSG_OGM
              from DB2RCO.CDL_RRL C
             inner join DB2RCO.MSG B
                on B.NR_CAD_CDL_RRL = C.NR_CAD_CDL_RRL
             where C.NR_UNCO_OPR in (&lista)
              with ur
        );

        create table work.prova_prt_msg as
        select * from connection to DB2RCO (
            select
                DIGITS(C.NR_UNCO_OPR) as OPR_TXT,
                P.*
              from DB2RCO.CDL_RRL C
             inner join DB2RCO.PRT_BEM_RLCD_MSG P
                on P.NR_CAD_CDL_RRL = C.NR_CAD_CDL_RRL
             where C.NR_UNCO_OPR in (&lista)
              with ur
        );

        create table work.prova_msg_cat as
        select * from connection to DB2RCO (
            select
                c.TBNAME,
                c.COLNO,
                c.NAME,
                c.COLTYPE,
                c.LENGTH,
                t.CARDF,
                t.STATSTIME
              from SYSIBM.SYSCOLUMNS c
             inner join SYSIBM.SYSTABLES t
                on t.CREATOR = c.TBCREATOR
               and t.NAME = c.TBNAME
             where c.TBCREATOR = 'DB2RCO'
               and c.TBNAME in ('PRT_BEM_RLCD_MSG', 'PRT_BEM', 'MSG')
             order by c.TBNAME, c.COLNO
              with ur
        );

        disconnect from DB2RCO;
    quit;

    /* Pelo numero da mensagem, so se a coluna existir. */
    %let tem_cd_msg=0;
    %if %sysfunc(exist(work.prova_msg_cat)) %then %do;
        proc sql noprint;
            select count(*) into :tem_cd_msg trimmed
              from work.prova_msg_cat
             where strip(TBNAME) = "PRT_BEM_RLCD_MSG" and strip(NAME) = "CD_MSG";
        quit;
    %end;

    /* Em outro PROC SQL: uma falha aqui nao apaga as mensagens. */
    proc sql;
        connect using DB2RCO;

        create table work.prova_prt_tam as
        select * from connection to DB2RCO (
            select
                'PRT_BEM_RLCD_MSG' as TABELA,
                count(*) as LINHAS,
                DIGITS(min(NR_CAD_CDL_RRL)) as MENOR_CDL,
                DIGITS(max(NR_CAD_CDL_RRL)) as MAIOR_CDL
              from DB2RCO.PRT_BEM_RLCD_MSG
             union all
            select
                'PRT_BEM',
                count(*),
                DIGITS(min(NR_CAD_CDL_RRL)),
                DIGITS(max(NR_CAD_CDL_RRL))
              from DB2RCO.PRT_BEM
              with ur
        );


        %if &tem_cd_msg > 0 %then %do;
            create table work.prova_prt_cod as
            select * from connection to DB2RCO (
                select P.*
                  from DB2RCO.PRT_BEM_RLCD_MSG P
                 where P.CD_MSG in (
                       select B.CD_MSG
                         from DB2RCO.CDL_RRL C
                        inner join DB2RCO.MSG B
                           on B.NR_CAD_CDL_RRL = C.NR_CAD_CDL_RRL
                        where C.NR_UNCO_OPR in (&lista))
                 fetch first 2000 rows only
                  with ur
            );
        %end;
        %else %put NOTE: PRT_BEM_RLCD_MSG sem a coluna CD_MSG.;

        create table work.prova_prt_car as
        select * from connection to DB2RCO (
            select P.*
              from DB2RCO.PRT_BEM_RLCD_MSG P
             where P.NR_CAR in (
                   select R.NR_CAR
                     from DB2RCO.CDL_RRL C
                    inner join DB2RCO.PRT_BEM R
                       on R.NR_CAD_CDL_RRL = C.NR_CAD_CDL_RRL
                    where C.NR_UNCO_OPR in (&lista))
            %if %length(%superq(cars)) > 0 %then %do;
                or upper(P.NR_CAR) in (&cars)
            %end;
             fetch first 2000 rows only
              with ur
        );

        disconnect from DB2RCO;
    quit;

    proc sql;
        connect using DB2RCO;
        create table work.prova_prt_bem as
        select * from connection to DB2RCO (
            select
                DIGITS(C.NR_UNCO_OPR) as OPR_TXT,
                R.NR_CAR
              from DB2RCO.CDL_RRL C
             inner join DB2RCO.PRT_BEM R
                on R.NR_CAD_CDL_RRL = C.NR_CAD_CDL_RRL
             where C.NR_UNCO_OPR in (&lista)
              with ur
        );
        disconnect from DB2RCO;
    quit;

    /* Dominio dos estados: so codigos e textos, nenhum dado de cliente. */
    proc sql;
        connect using DB2RCO;
        create table work.prova_tip_est as
        select * from connection to DB2RCO (
            select * from DB2RCO.TIP_EST_MSG with ur
        );
        disconnect from DB2RCO;
    quit;

%mend prova_mensagens;

%prova_mensagens;
