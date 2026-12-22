/* =====================================================================
   Etapa 6 - quanto da gleba estava dentro de cada versao do CAR

   A conta e feita no Oracle, sem trazer geometria. O denominador do
   percentual e a area da gleba, calculada pela mesma funcao.

   Cruza as glebas com as versoes escolhidas na etapa 5 (prova_car_sel),
   e nao mais com todas: na 0.6.0 eram 5.980 intersecoes. A captura em lote
   vai precisar ligar cada gleba so ao CAR da operacao.
   ===================================================================== */

%macro prova_sobrep;

    %local objetos;

    data work.prova_objetos;
        length ID $30;
        stop;
        ID = "";
    run;

    proc sql noprint;

        %if %sysfunc(exist(work.prova_utzo)) %then %do;
            insert into work.prova_objetos
            select distinct compress(CD_OBJ_ESPA, , "kd") from work.prova_utzo;
        %end;

        %if %sysfunc(exist(work.prova_utzo_hst)) %then %do;
            insert into work.prova_objetos
            select distinct compress(CD_OBJ_ESPA, , "kd") from work.prova_utzo_hst;
        %end;

        %if %sysfunc(exist(work.prova_rco)) %then %do;
            insert into work.prova_objetos
            select distinct prxchange("s/^0+//", 1, strip(INFD_TXT))
              from work.prova_rco
             where verify(INFD_TXT, "0 ") > 0;
        %end;

        %if %sysfunc(exist(work.prova_cop)) %then %do;
            insert into work.prova_objetos
            select distinct prxchange("s/^0+//", 1, strip(GLBA_TXT))
              from work.prova_cop
             where verify(GLBA_TXT, "0 ") > 0;
        %end;

        %if %sysfunc(exist(work.prova_obj)) %then %do;
            insert into work.prova_objetos
            select distinct compress(CD_OBJ_ESPA_GLBA, , "kd") from work.prova_obj;
        %end;

        select distinct cats("'", ID, "'")
          into :objetos separated by ", "
          from work.prova_objetos
         where not missing(ID);
    quit;

    %if not %symexist(prova_cars) %then %do;
        %put NOTE: A etapa do CAR nao rodou.;
        %return;
    %end;

    %if %length(%superq(objetos)) = 0 or %length(%superq(prova_cars)) = 0 %then %do;
        %put NOTE: Falta gleba ou CAR para calcular a sobreposicao.;
        %return;
    %end;

    proc sql;
        connect using ORASIG;

        create table work.prova_sobrep as
        select * from connection to ORASIG (
            select
                to_char(glba.cd_obj_espa_glba) as CD_OBJ_ESPA_GLBA,
                car.CD_CAR,
                to_char(car.CD_IDFR_CAR)       as CD_IDFR_CAR,
                car.DT_INC_VGC,
                car.DT_FIM_VGC,
                sdo_geom.sdo_area(glba.gem_dois_dim_obj_espa, 0.05) / 10000
                    as AREA_GLEBA_HA,
                nvl(sdo_geom.sdo_area(
                    sdo_geom.sdo_intersection(
                        glba.gem_dois_dim_obj_espa, car.OG_CAR, 0.05),
                    0.05), 0) / 10000
                    as AREA_DENTRO_HA
              from orasig.obj_espa_cptd_glba glba
             cross join orasig.CAR_ORG_EXNO car
             where glba.cd_obj_espa_glba in (&objetos)
               and glba.gem_dois_dim_obj_espa is not null
               and car.CD_CAR in (&prova_cars)
               %if %length(%superq(prova_versoes)) %then
               and car.CD_IDFR_CAR in (&prova_versoes);
        );

        disconnect from ORASIG;
    quit;

%mend prova_sobrep;

%prova_sobrep;
