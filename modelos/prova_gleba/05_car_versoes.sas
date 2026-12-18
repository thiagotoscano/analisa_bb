/* =====================================================================
   Etapa 5 - versoes de cada CAR, com vigencia e area

   E a consulta_car com lista no lugar de um codigo so, e sem o WKT: aqui
   interessa saber quais versoes existem e qual valia na contratacao.

   Cada codigo e conferido antes de entrar no literal do Oracle: so letras,
   digitos e hifen.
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

%mend prova_car;

%prova_car;
