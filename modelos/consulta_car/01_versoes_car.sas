/* =====================================================================
   Etapa unica - versoes de um CAR

   Tres diferencas em relacao ao programa do Enterprise Guide:

   1. Sem credencial no codigo. O original abria com

          %let usuario_oracle=...;  %let senha_oracle=...;
          proc sql; connect to oracle (user=... password=... path=...);

      com usuario e senha em texto claro, versionados junto com o projeto.
      Aqui o CONNECT USING reaproveita a LIBNAME ORASIG, que a plataforma
      monta a partir da senha digitada na tela e nunca grava em disco.

   2. Sem o codigo do CAR editado a mao. Ele chega em &cd_car, ja entre
      aspas simples, vindo do formulario.

   3. A geometria vem em OITO FATIAS de 4.000 caracteres, reunidas no SAS.

      O SQL do Oracle nao devolve VARCHAR2 maior que 4.000 bytes: um
      DBMS_LOB.SUBSTR pedindo 32.767 de uma vez nao traz o WKT inteiro -
      falha, ou volta cortado. Esta etapa pedia 32.767 de uma vez ate o
      programa Baixar Glebas, que ja rodava em producao, mostrar o
      contrario.

      A conversao fica na subconsulta e e calculada UMA VEZ por linha; as
      fatias so recortam o resultado pronto. Converter dentro de cada
      fatia faria o Oracle refazer oito vezes a parte mais cara.

   O pass-through e obrigatorio: SDO_UTIL.TO_WKTGEOMETRY e DBMS_LOB.SUBSTR
   sao funcoes do Oracle e nao existem no SQL do SAS. Ler a tabela pela
   LIBNAME traria OG_CAR como objeto espacial que o SAS nao sabe converter.

   Saida: work.car_versoes_wkt
   ===================================================================== */

/* O valor vai inteiro para dentro de um literal SQL do Oracle, entao e
   conferido antes: so letras, digitos, hifen e underscore. Uma aspa no
   formulario pararia aqui, e nao no banco.

   A palavra ERROR vai partida em dois literais de proposito. O SAS ecoa o
   fonte submetido dentro do log, e o executor decide que a etapa falhou
   quando acha essa palavra seguida de dois pontos no log - entao a linha
   abaixo, escrita inteira, reprovaria toda execucao, inclusive as validas.
   Partida, o eco nao dispara nada; o PUT concatena na hora de escrever, e
   so a mensagem de verdade aparece no log. Vale para qualquer .sas de
   modelo. */
data _null_;
    if prxmatch("/^[A-Za-z0-9_-]+$/", strip(&cd_car)) = 0 then
        put "ERR" "OR: Codigo de CAR invalido. Use apenas letras, digitos, hifen e underscore.";
run;

proc sql;
    connect using ORASIG;

    create table work.car_versoes_wkt as
    select * from connection to ORASIG (
        select
            CD_CAR,
            CD_IDFR_CAR,
            DT_INC_VGC,
            DT_FIM_VGC,
            DBMS_LOB.SUBSTR(WKT_COMPLETO, 4000, 1)     as WKT_1,
            DBMS_LOB.SUBSTR(WKT_COMPLETO, 4000, 4001)  as WKT_2,
            DBMS_LOB.SUBSTR(WKT_COMPLETO, 4000, 8001)  as WKT_3,
            DBMS_LOB.SUBSTR(WKT_COMPLETO, 4000, 12001) as WKT_4,
            DBMS_LOB.SUBSTR(WKT_COMPLETO, 4000, 16001) as WKT_5,
            DBMS_LOB.SUBSTR(WKT_COMPLETO, 4000, 20001) as WKT_6,
            DBMS_LOB.SUBSTR(WKT_COMPLETO, 4000, 24001) as WKT_7,
            DBMS_LOB.SUBSTR(WKT_COMPLETO, 4000, 28001) as WKT_8
          from (
            select
                CD_CAR,
                CD_IDFR_CAR,
                DT_INC_VGC,
                DT_FIM_VGC,
                SDO_UTIL.TO_WKTGEOMETRY(OG_CAR) as WKT_COMPLETO
              from ORASIG.CAR_ORG_EXNO
             where CD_CAR = &cd_car
             order by DT_INC_VGC
        )
    );

    disconnect from ORASIG;
quit;

/* Reune as oito fatias numa coluna so. cats junta sem inserir espaco,
   que e o que preserva o WKT. */
data work.car_versoes_wkt;

    length WKT $32767;

    set work.car_versoes_wkt;

    WKT = cats(WKT_1, WKT_2, WKT_3, WKT_4, WKT_5, WKT_6, WKT_7, WKT_8);

    drop WKT_1 WKT_2 WKT_3 WKT_4 WKT_5 WKT_6 WKT_7 WKT_8;

run;
