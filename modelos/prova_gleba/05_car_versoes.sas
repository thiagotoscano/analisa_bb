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
   ===================================================================== */

%macro prova_car;

    %global prova_cars;
    %let prova_cars=;

    %if not %sysfunc(exist(work.p_cars)) %then %do;
        %put NOTE: Nenhum CAR informado.;
        %return;
    %end;

    proc sql noprint;
        select distinct cats("'", CD_CAR, "'")
          into :prova_cars separated by ", "
          from work.p_cars
         where prxmatch("/^[A-Za-z0-9-]+$/", strip(CD_CAR)) > 0;
    quit;

    %if %length(%superq(prova_cars)) = 0 %then %do;
        %put NOTE: Nenhum codigo de CAR valido.;
        %return;
    %end;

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
