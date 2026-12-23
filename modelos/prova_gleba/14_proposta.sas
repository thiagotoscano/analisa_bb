/* =====================================================================
   Etapa 14 - busca pela proposta e pela operacao (prova 0.6.9)

   0.6.10: o apelido da coluna longa saia colado ("ASNRO_UNIC_OPR"), porque
   o cats() tira o espaco de ") as "; agora vai com catx.

   Na fase de proposta ainda nao ha numero unico: ele so existe depois da
   formalizacao. Esta etapa mapeia como chegar a operacao por outros
   numeros, usando os casos da prova, que ja tem os tres:
     proposta   RESULTS.TCOP183_TXT.NRO_PROP ou DB2COP.DSCL_OPR.NR_PRPT
     operacao   DB2COP.DSCL_OPR.NR_OPR (COP) ou TCOP183_TXT.NRO_OPER (XER)
     unico      a lista da prova

   prova_cat_prop        colunas de DB2COP.TCOP183 (PROPOSTA), TCOP100
                         (OPERACAO), TCOP406P (variacao do XER), OPR_VCLD
                         e VRC_OPR_ITEM_PPTO, so pelo catalogo
   prova_prop_183        linhas da TCOP183 pela proposta e pelo unico
   prova_opr_100         linhas da TCOP100 pela operacao, pela proposta
                         e pelo unico
   prova_prop_sem_unico  quantas propostas da RESULTS.TCOP183_TXT estao
                         sem numero unico: so contagem e data

   As colunas de cada leitura vem do catalogo. Decimal de 16 digitos ou
   mais vem como texto (DIGITS): o numerico do SAS perde o final de um
   numero de 17 digitos. Coluna de objeto grande (LOB, XML) fica de fora.
   ===================================================================== */

%macro prova_ler(tabela=, chaves=, de=, saida=, rotulo=);
    /* Le DB2COP.&tabela pela primeira coluna de &chaves que o catalogo
       tiver, com os valores de work.&de (coluna CHAVE, so digitos). */
    %local col tipo tam valores lista i nome;
    %let col=;

    %let i = 1;
    %do %while (%length(%scan(&chaves, &i, %str( ))) and %length(&col) = 0);
        %let nome = %scan(&chaves, &i, %str( ));
        proc sql noprint;
            select strip(NAME), strip(COLTYPE), LENGTH
              into :col trimmed, :tipo trimmed, :tam trimmed
              from work.prova_cat_prop
             where strip(TBNAME) = "&tabela" and strip(NAME) = "&nome";
        quit;
        %let i = %eval(&i + 1);
    %end;

    %if %length(&col) = 0 %then %do;
        %put NOTE: PROVA_PROP DB2COP.&tabela sem nenhuma das colunas &chaves..;
        %return;
    %end;

    %if not %sysfunc(exist(work.&de)) %then %return;

    %let valores=;
    %if &tipo = CHAR or &tipo = VARCHAR %then %do;
        %if &tam > 20 %then %let tam = 20;
        proc sql noprint;
            select distinct V into :valores separated by ", "
              from (select cats("'", CHAVE, "'") as V from work.&de
                    union
                    select cats("'", put(input(CHAVE, 20.), z&tam..), "'") as V from work.&de);
        quit;
    %end;
    %else %do;
        proc sql noprint;
            select distinct CHAVE into :valores separated by ", " from work.&de;
        quit;
    %end;

    %if %length(%superq(valores)) = 0 %then %return;

    proc sql noprint;
        select case
                 when strip(COLTYPE) in ("DECIMAL", "BIGINT") and LENGTH >= 16
                   then catx(" ", cats("DIGITS(T.", NAME, ")"), "as", NAME)
                 else cats("T.", NAME)
               end
          into :lista separated by ", "
          from work.prova_cat_prop
         where strip(TBNAME) = "&tabela"
           and strip(COLTYPE) not in ("BLOB", "CLOB", "DBCLOB", "XML", "ROWID",
                                      "LONGVAR", "LONGVARG", "BINARY", "VARBIN")
           and not (strip(COLTYPE) = "VARCHAR" and LENGTH > 1000)
         order by COLNO;
    quit;

    %put NOTE: PROVA_PROP DB2COP.&tabela pela &col (&tipo) - &rotulo..;

    %if %sysfunc(exist(work._prova_prop)) %then %do;
        proc delete data=work._prova_prop; run;
    %end;

    proc sql;
        connect using DB2COP;
        create table work._prova_prop as
        select "&rotulo" as ACHADA_POR length=10, "&col" as CHAVE_COL length=32, *
          from connection to DB2COP (
            select &lista
              from DB2COP.&tabela T
             where T.&col in (&valores)
              with ur
        );
        disconnect from DB2COP;
    quit;

    %if %sysfunc(exist(work._prova_prop)) %then %do;
        proc append base=work.&saida data=work._prova_prop force; run;
    %end;
%mend prova_ler;

%macro prova_proposta;

    proc sql;
        connect using DB2COP;
        create table work.prova_cat_prop as
        select * from connection to DB2COP (
            select c.TBCREATOR, c.TBNAME, c.NAME, c.COLTYPE, c.LENGTH, c.COLNO
              from SYSIBM.SYSCOLUMNS c
             where c.TBCREATOR = 'DB2COP'
               and c.TBNAME in ('TCOP183', 'TCOP100', 'TCOP406P', 'OPR_VCLD', 'VRC_OPR_ITEM_PPTO')
             order by c.TBNAME, c.COLNO
              with ur
        );
        disconnect from DB2COP;
    quit;

    /* os tres numeros conhecidos de cada caso, so digitos, sem zero a esquerda */
    data work.prova_k_prop(keep=CHAVE) work.prova_k_opr(keep=CHAVE);
        length CHAVE $20;
        set %if %sysfunc(exist(work.prova_base)) %then work.prova_base(keep=NRO_PROP NRO_OPER in=b);
            %if %sysfunc(exist(work.prova_dscl)) %then work.prova_dscl(keep=NR_PRPT NR_OPR in=d);
            ;
        %if %sysfunc(exist(work.prova_base)) %then %do;
        if b then do;
            CHAVE = compress(cats(NRO_PROP), , "kd"); link prop;
            CHAVE = compress(cats(NRO_OPER), , "kd"); link opr;
        end;
        %end;
        %if %sysfunc(exist(work.prova_dscl)) %then %do;
        if d then do;
            CHAVE = compress(cats(NR_PRPT), , "kd"); link prop;
            CHAVE = compress(cats(NR_OPR), , "kd");  link opr;
        end;
        %end;
        return;
        prop:
            if verify(CHAVE, "0 ") > 0 then do;
                CHAVE = substr(CHAVE, verify(CHAVE, "0")); output work.prova_k_prop;
            end;
            return;
        opr:
            if verify(CHAVE, "0 ") > 0 then do;
                CHAVE = substr(CHAVE, verify(CHAVE, "0")); output work.prova_k_opr;
            end;
            return;
    run;

    data work.prova_k_unico(keep=CHAVE);
        length CHAVE $20;
        set work.p_operacoes;
        CHAVE = compress(NR_UNCO_OPR, , "kd");
        if verify(CHAVE, "0 ") > 0 then do;
            CHAVE = substr(CHAVE, verify(CHAVE, "0")); output;
        end;
    run;

    %prova_ler(tabela=TCOP183, chaves=NRO_PROP NR_PRPT NUM_PROP, de=prova_k_prop,
               saida=prova_prop_183, rotulo=PROPOSTA);
    %prova_ler(tabela=TCOP183, chaves=NR_UNCO_OPR NRO_UNIC_OPR NR_UNCO_CTR_OPR, de=prova_k_unico,
               saida=prova_prop_183, rotulo=UNICO);

    %prova_ler(tabela=TCOP100, chaves=NRO_OPER NR_OPR NUM_OPER NRO_OPR, de=prova_k_opr,
               saida=prova_opr_100, rotulo=OPERACAO);
    %prova_ler(tabela=TCOP100, chaves=NRO_PROP NR_PRPT NUM_PROP, de=prova_k_prop,
               saida=prova_opr_100, rotulo=PROPOSTA);
    %prova_ler(tabela=TCOP100, chaves=NR_UNCO_OPR NRO_UNIC_OPR NR_UNCO_CTR_OPR, de=prova_k_unico,
               saida=prova_opr_100, rotulo=UNICO);

    /* A copia do servidor SAS traz proposta ainda sem numero unico? Uma
       leitura inteira da tabela, so para contar. */
    proc sql;
        create table work.prova_prop_sem_unico as
        select count(*) as TOTAL,
               sum(verify(cats(NR_UNCO_OPR), "0 ") = 0) as SEM_UNICO,
               max(DTA_PROP) as ULTIMA_PROP,
               max(case when verify(cats(NR_UNCO_OPR), "0 ") = 0 then DTA_PROP end) as ULTIMA_SEM_UNICO
          from RESULTS.TCOP183_TXT;
    quit;

%mend prova_proposta;

%prova_proposta;
