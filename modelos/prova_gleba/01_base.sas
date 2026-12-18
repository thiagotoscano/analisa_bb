/* =====================================================================
   Etapa 1 - operacoes e todas as chaves que elas podem ter

   Nao traz nome nem MCI: a prova nao precisa deles.

   work.prova_chaves tem uma linha por numero candidato. O dicionario diz
   que NR_OBJ_NEG_CRD, na tabela de gleba, pode ser uma proposta, uma
   operacao do COP ou uma operacao do XER. O Enterprise Guide so tentava a
   proposta, e voltou zero linhas.
   ===================================================================== */

proc sql;
    create table work.prova_base as
    select distinct
        t1.NR_UNCO_OPR,
        t1.NRO_UNIC_OPR,
        t1.NRO_PROP,
        t1.NRO_OPER,
        t1.NR_REF_RCR,
        t1.SG_SIS_OGM,
        t1.DTA_PROP,
        t1.DTA_PARA_FORM
      from RESULTS.TCOP183_TXT t1
     inner join WORK.p_operacoes t2
        on t1.NR_UNCO_OPR = t2.NR_UNCO_OPR;
quit;

data work.prova_chaves;

    length ORIGEM $10 CHAVE $20;
    set work.prova_base;

    /* NRO_UNIC_OPR e numerico de 8 bytes. Se tiver 17 digitos, o ultimo
       pode estar errado; por isso UNICO, que e texto, entra tambem. */
    ORIGEM = "PROPOSTA"; CHAVE = put(NRO_PROP, 20. -l);     link grava;
    ORIGEM = "CONTRATO"; CHAVE = cats(NRO_OPER);            link grava;
    ORIGEM = "INTERNO";  CHAVE = put(NRO_UNIC_OPR, 20. -l); link grava;
    ORIGEM = "UNICO";    CHAVE = NR_UNCO_OPR;               link grava;
    return;

    grava:
        CHAVE = compress(CHAVE, , "kd");
        if verify(CHAVE, "0 ") > 0 then do;
            CHAVE = substr(CHAVE, verify(CHAVE, "0"));
            output;
        end;
    return;

    keep NR_UNCO_OPR ORIGEM CHAVE;
run;
