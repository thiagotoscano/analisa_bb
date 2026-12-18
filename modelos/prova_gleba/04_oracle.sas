/* =====================================================================
   Etapa 4 - as glebas existem no Oracle e tem geometria?

   Duas perguntas, porque o parecer traz dois numeros:

     prova_utzo   o numero e uma UTILIZACAO (NR_UTZO_GER)?
     prova_obj    o numero e a GLEBA em si (CD_OBJ_ESPA_GLBA)?

   Hipotese a confirmar: "gleba utilizada" e a utilizacao e "gleba
   informada" e a gleba. O dicionario diz que cada uso de uma geometria
   recebe um numero novo, e nos dois pareceres desfavoraveis a informada se
   repete enquanto a utilizada muda.

   As glebas vem dos dois caminhos e do parametro, o que existir.
   ===================================================================== */

%macro prova_oracle;

    %local lista;

    data work.prova_ids;
        length ID $30;
        stop;
        ID = "";
    run;

    proc sql noprint;

        %if %sysfunc(exist(work.prova_cop)) %then %do;
            insert into work.prova_ids
            select distinct compress(UTZO_TXT, , "kd") from work.prova_cop;
        %end;

        %if %sysfunc(exist(work.prova_rco)) %then %do;
            insert into work.prova_ids
            select distinct compress(UTZO_TXT, , "kd") from work.prova_rco;
        %end;

        %if %sysfunc(exist(work.p_glebas)) %then %do;
            insert into work.prova_ids
            select distinct compress(NR_GLEBA, , "kd") from work.p_glebas;
        %end;

        select distinct
               cats("'", prxchange("s/^0+//", 1, strip(ID)), "'")
          into :lista separated by ", "
          from work.prova_ids
         where verify(ID, "0 ") > 0;
    quit;

    %if %length(%superq(lista)) = 0 %then %do;
        %put NOTE: Nenhuma gleba para procurar no Oracle.;
        %return;
    %end;

    proc sql;
        connect using ORASIG;

        create table work.prova_utzo as
        select * from connection to ORASIG (
            select
                trim(utz.nr_utzo_ger)       as NR_UTZO_GER,
                utz.sg_sis_utzo_ger         as SG_SIS_UTZO_GER,
                utz.ts_utzo_ger             as TS_UTZO_GER,
                to_char(utz.cd_obj_espa)    as CD_OBJ_ESPA,
                glba.nr_tam_area_glba       as NR_TAM_AREA_GLBA,
                glba.cd_umd_area_glba       as CD_UMD_AREA_GLBA,
                case when glba.gem_dois_dim_obj_espa is null
                     then 0 else 1 end      as TEM_GEOMETRIA
              from orasig.utzo_ger_obj_neg_crd utz
              left join orasig.obj_espa_cptd_glba glba
                on utz.cd_obj_espa = glba.cd_obj_espa_glba
             where trim(utz.nr_utzo_ger) in (&lista)
        );

        /* Utilizacao que deixou de valer migra para o historico. Uma
           operacao desclassificada pode ter a sua so ali. */
        create table work.prova_utzo_hst as
        select * from connection to ORASIG (
            select
                to_char(h.nr_utzo_gem)      as NR_UTZO_GER,
                to_char(h.cd_obj_espa)      as CD_OBJ_ESPA,
                h.sg_sis_utzo_gem           as SG_SIS_UTZO_GER,
                h.ts_utzo_gem               as TS_UTZO_GER,
                h.ts_hst_utzo_gem_obj       as TS_HISTORICO
              from orasig.hst_utzo_ger_obj h
             where h.nr_utzo_gem in (&lista)
        );

        create table work.prova_obj as
        select * from connection to ORASIG (
            select
                to_char(glba.cd_obj_espa_glba) as CD_OBJ_ESPA_GLBA,
                glba.nr_tam_area_glba          as NR_TAM_AREA_GLBA,
                case when glba.gem_dois_dim_obj_espa is null
                     then 0 else 1 end         as TEM_GEOMETRIA
              from orasig.obj_espa_cptd_glba glba
             where glba.cd_obj_espa_glba in (&lista)
        );

        disconnect from ORASIG;
    quit;

%mend prova_oracle;

%prova_oracle;
