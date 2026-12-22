/* =====================================================================
   Etapa 5 - versoes de cada CAR, com vigencia e area

   E a consulta_car com lista no lugar de um codigo so, e sem o WKT: aqui
   interessa saber quais versoes existem e qual valia na contratacao.

   Cada codigo e conferido antes de entrar no literal do Oracle: so letras,
   digitos e hifen.

   prova_car_sel  as versoes que o parecer usa, escolhidas aqui, uma vez,
                  sem voltar ao Oracle: para cada data de emissao da prova,
                  a ultima versao iniciada ate a data (a vigente, ou a
                  anterior mais proxima quando a data cai num buraco entre
                  versoes, como no caso 4); e a mais recente de cada CAR.
                  As etapas 6, 9 e 12 so cruzam estas. Antes cruzavam todas
                  (5.980 e 2.433 intersecoes na 0.6.0), e a prova levava
                  uns 20 minutos.

   0.6.3: O CAR VEM DA OPERACAO. Ninguem precisa digitar o CAR: entram o
   da operacao hoje (PRT_BEM.NR_CAR) e o de cada mensagem do RCO
   (PRT_BEM_RLCD_MSG.NR_CAR, inclusao e alteracoes), da etapa 11, que
   agora roda antes desta. O CAR digitado continua valendo e soma.
   Todo codigo e normalizado para UF-1234567-32 caracteres (com e sem
   hifen nas bases) e conferido pelo formato antes de ir ao Oracle.
   ===================================================================== */

/* 1 se o conjunto existe e tem a coluna, 0 se nao. */
%macro prova_tem_coluna(ds, coluna);
    %local id n;
    %let n=0;
    %if %sysfunc(exist(&ds)) %then %do;
        %let id=%sysfunc(open(&ds));
        %if &id %then %do;
            %let n=%sysfunc(varnum(&id, &coluna));
            %let id=%sysfunc(close(&id));
        %end;
    %end;
    %eval(&n > 0)
%mend prova_tem_coluna;

%macro prova_car;

    %global prova_cars;
    %local fontes sep;
    %let prova_cars=;
    %let fontes=;
    %let sep=;

    %if %prova_tem_coluna(work.p_cars, CD_CAR) %then %do;
        %let fontes=&fontes &sep select CD_CAR as CAR from work.p_cars;
        %let sep=union all;
    %end;
    %if %prova_tem_coluna(work.prova_prt_bem, NR_CAR) %then %do;
        %let fontes=&fontes &sep select NR_CAR as CAR from work.prova_prt_bem;
        %let sep=union all;
    %end;
    %if %prova_tem_coluna(work.prova_prt_cod, NR_CAR) %then %do;
        %let fontes=&fontes &sep select NR_CAR as CAR from work.prova_prt_cod;
        %let sep=union all;
    %end;

    %if %length(%superq(fontes)) = 0 %then %do;
        %put NOTE: Nenhum CAR digitado nem achado na operacao.;
        %return;
    %end;

    proc sql;
        create table work.prova_cars_todos as
        select distinct upcase(compress(CAR, , "kad")) as LIMPO length=80
          from (&fontes);
    quit;

    data work.prova_cars_lista;
        set work.prova_cars_todos;
        length CD_CAR $ 44;
        if prxmatch("/^[A-Z]{2}[0-9]{7}[A-F0-9]{32}$/", strip(LIMPO)) then do;
            CD_CAR = catx("-", substr(LIMPO, 1, 2), substr(LIMPO, 3, 7), substr(LIMPO, 10, 32));
            output;
        end;
        keep CD_CAR;
    run;

    proc sql noprint;
        select distinct cats("'", CD_CAR, "'")
          into :prova_cars separated by ", "
          from work.prova_cars_lista;
    quit;

    %if %length(%superq(prova_cars)) = 0 %then %do;
        %put NOTE: Nenhum codigo de CAR valido.;
        %return;
    %end;
    %put NOTE: CARs para o Oracle: &sqlobs..;

    proc sql;
        connect using ORASIG;

        create table work.prova_car as
        select * from connection to ORASIG (
            select
                car.CD_CAR,
                to_char(car.CD_IDFR_CAR) as CD_IDFR_CAR,
                car.DT_INC_VGC,
                car.DT_FIM_VGC,
                car.TX_EST_CAR,
                car.DT_ATL_CAR,
                sdo_geom.sdo_area(car.OG_CAR, 0.05) / 10000 as AREA_CAR_HA
              from ORASIG.CAR_ORG_EXNO car
             where car.CD_CAR in (&prova_cars)
             order by car.CD_CAR, car.DT_INC_VGC
        );

        disconnect from ORASIG;
    quit;

    %global prova_versoes;
    %let prova_versoes=;

    /* Sem as versoes (Oracle fora), nao ha o que escolher: as etapas
       seguintes voltam ao criterio antigo. */
    %if not %sysfunc(exist(work.prova_car)) %then %return;

    /* Datas de emissao; DT_EMS pode vir como data ou como data e hora.
       Sem a cedula, fica so a versao mais recente de cada CAR. */
    %if %sysfunc(exist(work.prova_cdl)) %then %do;
        data work.prova_datas;
            set work.prova_cdl(keep=DT_EMS);
            where not missing(DT_EMS);
            D = ifn(DT_EMS > 1e6, datepart(DT_EMS), DT_EMS);
            keep D;
        run;
    %end;
    %else %do;
        data work.prova_datas;
            D = .;
            stop;
        run;
    %end;

    data work.prova_car_dia;
        set work.prova_car;
        INICIO = ifn(DT_INC_VGC > 1e6, datepart(DT_INC_VGC), DT_INC_VGC);
    run;

    proc sql;
        create table work.prova_car_sel as
        select distinct c.CD_CAR, c.CD_IDFR_CAR
          from work.prova_car_dia c
         where c.INICIO = (select max(c2.INICIO) from work.prova_car_dia c2
                            where c2.CD_CAR = c.CD_CAR)
        union
        select distinct c.CD_CAR, c.CD_IDFR_CAR
          from work.prova_car_dia c, work.prova_datas d
         where c.INICIO = (select max(c2.INICIO) from work.prova_car_dia c2
                            where c2.CD_CAR = c.CD_CAR and c2.INICIO <= d.D);

        select distinct strip(CD_IDFR_CAR)
          into :prova_versoes separated by ", "
          from work.prova_car_sel
         where prxmatch("/^[0-9]+$/", strip(CD_IDFR_CAR)) > 0;
    quit;

%mend prova_car;

%prova_car;
