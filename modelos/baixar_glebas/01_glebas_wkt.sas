/* ==================================================================
   EXTRAÇÃO DE GLEBAS COM GEOMETRIA WKT

   Convertido de "Baixar Glebas Oficial 1.egp", de Clayton Gomes
   Igarashi. A lógica de lotes, validação e montagem do WKT é a dele,
   e está intacta — três coisas mudaram, todas nas bordas:

   1. A senha saiu do código. O original trazia
          %let usuario_oracle=...;  %let senha_oracle=...;
      em texto claro. Aqui o CONNECT USING reaproveita a LIBNAME
      ORASIG, montada a partir da senha digitada na tela.

   2. A lista não vem mais de um .txt no servidor. Vem do formulário,
      como parâmetro, e a plataforma a materializa em WORK.P_UTILIZACOES.
      Duas pessoas podem rodar ao mesmo tempo com listas diferentes, o
      que o arquivo único no servidor não permitia.

   3. O CSV não é mais gravado numa pasta do servidor. A saída volta
      para a tela, com download em CSV brasileiro ou internacional.

   O checkpoint de retomada funciona, e é o motivo de este modelo
   existir na plataforma: uma lista de milhões de linhas leva horas, e
   uma queda de rede não pode custar o processamento inteiro. Ele grava
   na área de trabalho informada na barra lateral (library ANLTRAB) e se
   desliga sozinho quando essa área não existe.

   Entrada:
       WORK.P_UTILIZACOES, do parâmetro "utilizacoes"
       Uma coluna NR_UTZO_GER

   Saídas:
       WORK.GLEBAS_WKT
       WORK.CONTROLE_FINAL
       glebas_wkt.csv na pasta permanente

   Geometria:
       GEM_DOIS_DIM_OBJ_ESPA
       SRID esperado: 4674

   Checkpoint de retomada (ver USAR_CHECKPOINT abaixo):
       Cada lote concluído é gravado imediatamente numa área
       permanente (CHKPT.CKP_* / CHKPT.CTL_*). Se a execução for
       interrompida, uma nova execução do MESMO conteúdo de lista
       pula os lotes já concluídos. Os arquivos de checkpoint são
       apagados automaticamente ao final de uma execução concluída
       com sucesso. Se o ambiente não permitir LIBNAME/gravação
       persistente nessa pasta, mude USAR_CHECKPOINT para 0 — o
       script volta ao comportamento original (sem retomada).
   ================================================================== */

/* ------------------------------------------------------------------
   UMA ADAPTACAO QUE NAO SE VE

   Os %put de erro deste programa foram escritos partidos, como
   ERR%str(OR):, e nunca com a palavra inteira. O SAS ecoa o fonte
   submetido dentro do log, e o executor decide que a etapa falhou
   quando acha essa palavra seguida de dois pontos - entao escreve-la
   por extenso aqui, ainda que dentro de um comentario, reprovaria TODA
   execucao, inclusive as que derem certo.

   %str(OR) e resolvido pelo macro na hora de escrever: a palavra chega
   inteira ao log quando o erro acontece, e so entao.

   Este comentario ja caiu nessa armadilha uma vez.
   ------------------------------------------------------------------ */

/* ==================================================================
   1. CONFIGURAÇÕES
   ================================================================== */

/* Quantidade máxima de utilizações por lote */
%let tamanho_lote=900;

/* Ativa (1) ou desativa (0) o checkpoint de retomada entre lotes.
   Deixe 0 se o ambiente não permitir LIBNAME apontando para a
   pasta permanente, ou se preferir sempre reprocessar do zero. */
/* O checkpoint grava fora de WORK, e por isso depende da ÁREA DE
   TRABALHO da plataforma — a library ANLTRAB, informada na barra
   lateral. Sem ela não há onde gravar, e a retomada se desliga sozinha.

   O parâmetro "retomada" do formulário liga ou desliga; sem ele, fica
   desligado. %symexist evita erro quando o modelo roda sem o parâmetro. */
%let usar_checkpoint=0;

%macro definir_retomada;

    %if %symexist(retomada) %then %do;

        %if &retomada.=1 and %sysfunc(libref(anltrab))=0 %then %do;

            %let usar_checkpoint=1;

        %end;
        %else %if &retomada.=1 %then %do;

            %put NOTE: Retomada pedida, mas a área de trabalho (ANLTRAB) não;
            %put NOTE: está atribuída. O processamento segue sem retomada.;

        %end;

    %end;

%mend definir_retomada;

%definir_retomada;

/* Comprime as tabelas geradas nesta sessão. A coluna WKT é
   reservada com $32767 por linha, mas a maioria das glebas usa
   só uma fração disso — a compressão evita gravar em disco o
   espaço não usado de cada observação (WORK e, com checkpoint
   ativo, também a área permanente de checkpoint). */
options compress=char;


/* A conexão Oracle vem da LIBNAME ORASIG, atribuída pela plataforma
   com a senha digitada na tela. Nenhuma credencial aqui. */


/* ==================================================================
   2.1 BIBLIOTECA DO CHECKPOINT

   CHKPT passa a ser um apelido de ANLTRAB, a área de trabalho que a
   plataforma atribuiu — em vez de uma pasta escolhida aqui dentro. O
   resto do programa continua escrevendo em chkpt.* sem saber a
   diferença.

   Duas consequências de usar a área da plataforma: a permissão de
   escrita já foi conferida na hora de atribuir, e o executor reconhece
   esse destino como legítimo, em vez de recusar o programa.
   ================================================================== */

%if &usar_checkpoint.=1 %then %do;

    libname chkpt (anltrab);

%end;


/* ==================================================================
   3. LER A LISTA DE NÚMEROS DE UTILIZAÇÃO
      (seções 3 e 4 do original: validar o arquivo e lê-lo)

   A lista chega do formulário. parametros.py já a validou, tirou os
   vazios e a materializou em WORK.P_UTILIZACOES com a coluna
   NR_UTZO_GER — o mesmo nome que o resto do programa espera.
   ================================================================== */

%macro validar_entrada;

    %if not %sysfunc(exist(work.p_utilizacoes)) %then %do;

        %put ERR%str(OR): A lista de utilizações não chegou.;
        %put ERR%str(OR): Informe ao menos um número no formulário.;

        %abort cancel;

    %end;

%mend validar_entrada;

%validar_entrada;


data work.lista_utilizacoes;

    length nr_utzo_ger $30;

    set work.p_utilizacoes;

    nr_utzo_ger=strip(nr_utzo_ger);

    if not missing(nr_utzo_ger);

run;


/* ==================================================================
   5. REMOVER DUPLICIDADES
   ================================================================== */

proc sort
    data=work.lista_utilizacoes
    out=work.lista_utilizacoes_unicas
    nodupkey;

    by nr_utzo_ger;

run;


/* ==================================================================
   6. VALIDAR OS IDENTIFICADORES
   ================================================================== */

data work.lista_utilizacoes_validas
     work.lista_utilizacoes_invalidas;

    set work.lista_utilizacoes_unicas;

    nr_utzo_ger=strip(nr_utzo_ger);

    if not missing(nr_utzo_ger)
       and notdigit(cats(nr_utzo_ger))=0
    then
        output work.lista_utilizacoes_validas;
    else
        output work.lista_utilizacoes_invalidas;

run;


/* ==================================================================
   7. CONTAR REGISTROS IMPORTADOS, VÁLIDOS E INVÁLIDOS
   ================================================================== */

proc sql noprint;

    select count(*)
        into :quantidade_importada trimmed
    from work.lista_utilizacoes;

    select count(*)
        into :quantidade_unica trimmed
    from work.lista_utilizacoes_unicas;

    select count(*)
        into :quantidade_valida trimmed
    from work.lista_utilizacoes_validas;

    select count(*)
        into :quantidade_invalida trimmed
    from work.lista_utilizacoes_invalidas;

quit;


%put NOTE: Quantidade importada = &quantidade_importada.;
%put NOTE: Quantidade sem duplicidades = &quantidade_unica.;
%put NOTE: Quantidade válida = &quantidade_valida.;
%put NOTE: Quantidade inválida = &quantidade_invalida.;


/* Interrompe se nenhum identificador válido foi encontrado */

%macro validar_quantidade;

    %if &quantidade_valida.=0 %then %do;

        %put ERR%str(OR): Nenhum número de utilização válido foi encontrado.;
        %abort cancel;

    %end;

%mend validar_quantidade;

%validar_quantidade;


/* Exibe os valores inválidos, caso existam */

%macro exibir_utilizacoes_invalidas;

    %if &quantidade_invalida. > 0 %then %do;

        proc print
            data=work.lista_utilizacoes_invalidas
            noobs;

            title "Números de utilização inválidos";

        run;

        title;

    %end;

%mend exibir_utilizacoes_invalidas;


/* Executa a macro */
%exibir_utilizacoes_invalidas;


/* ==================================================================
   7.1 CALCULAR ASSINATURA E INICIALIZAR O CHECKPOINT
   ================================================================== */

%global
    assinatura_lista
    checkpoint_dataset
    controle_dataset
    lotes_ja_processados;

%let assinatura_lista=semcheckpoint;
%let checkpoint_dataset=;
%let controle_dataset=;
%let lotes_ja_processados=;


/*
   Toda a lógica condicional fica dentro da macro.
   Isso evita %IF aninhado em código aberto.
*/
%macro inicializar_checkpoint;

    %if &usar_checkpoint.=1 %then %do;

        data _null_;

            set work.lista_utilizacoes_validas
                end=ultima;

            retain soma_ids 0;

            soma_ids + input(
                nr_utzo_ger,
                ?? 32.
            );

            if ultima then
                call symputx(
                    'assinatura_lista',
                    catx(
                        '_',
                        put(_n_, 8.),
                        put(soma_ids, 15.)
                    ),
                    'G'
                );

        run;


        %put NOTE: Assinatura da lista = &assinatura_lista.;


        %let checkpoint_dataset=
            chkpt.ckp_&assinatura_lista.;

        %let controle_dataset=
            chkpt.ctl_&assinatura_lista.;


        /*
           Cria a tabela de controle somente quando ainda
           não houver checkpoint para essa lista.
        */
        %if not %sysfunc(
            exist(&controle_dataset.)
        ) %then %do;

            data &controle_dataset.;

                length
                    nr_lote 8
                    dthr_processamento 8;

                format
                    dthr_processamento datetime20.;

                stop;

            run;

        %end;


        /*
           Recupera os lotes concluídos anteriormente.
        */
        proc sql noprint;

            select distinct nr_lote

            into :lotes_ja_processados
                separated by ' '

            from &controle_dataset.

            order by nr_lote;

        quit;


        %if %length(
            %superq(lotes_ja_processados)
        ) > 0 %then %do;

            %put NOTE: ================================================;
            %put NOTE: Retomando execução anterior.;
            %put NOTE: Lotes concluídos = &lotes_ja_processados.;
            %put NOTE: ================================================;

        %end;

    %end;

%mend inicializar_checkpoint;


/* Executa a inicialização */
%inicializar_checkpoint;

/* ==================================================================
   8. DIVIDIR A LISTA EM LOTES
   ================================================================== */

data work.lista_utilizacoes_lotes;

    set work.lista_utilizacoes_validas;

    nr_ordem=_n_;

    nr_lote=ceil(
        nr_ordem / &tamanho_lote.
    );

run;


/* ==================================================================
   9. IDENTIFICAR A QUANTIDADE TOTAL DE LOTES
   ================================================================== */

proc sql noprint;

    select max(nr_lote)
        into :total_lotes trimmed

    from work.lista_utilizacoes_lotes;

quit;

%put NOTE: Tamanho de cada lote = &tamanho_lote.;
%put NOTE: Quantidade total de lotes = &total_lotes.;


/* ==================================================================
   10. MACRO DE PROCESSAMENTO DE UM LOTE
   ================================================================== */

%macro processar_lote(numero_lote);

	%local
	    lista_lote
	    quantidade_lote
	    quantidade_resultado
	    dthr_checkpoint;

    /* --------------------------------------------------------------
       10.1. Montar a lista do lote para o filtro Oracle
       -------------------------------------------------------------- */

    proc sql noprint;

        select quote(
                   strip(nr_utzo_ger),
                   "'"
               )

        into :lista_lote separated by ','

        from work.lista_utilizacoes_lotes

        where nr_lote=&numero_lote.

        order by nr_ordem;

        %let quantidade_lote=&sqlobs.;

    quit;


    %put NOTE: ================================================;
    %put NOTE: Iniciando lote &numero_lote. de &total_lotes.;
    %put NOTE: Utilizações no lote = &quantidade_lote.;


    /* --------------------------------------------------------------
       10.2. Eliminar eventual resultado residual do lote anterior

       Isso evita que uma falha de consulta faça o SAS reutilizar
       acidentalmente uma tabela anterior.
       -------------------------------------------------------------- */

    proc datasets library=work nolist;

        delete glebas_lote_atual;

    quit;


    /* --------------------------------------------------------------
       10.3. Consultar as glebas e converter a geometria para WKT

       A conversão SDO_UTIL.TO_WKTGEOMETRY é calculada em uma
       subconsulta (WKT_COMPLETO), UMA VEZ por gleba. A consulta
       externa apenas fatia (DBMS_LOB.SUBSTR) esse resultado já
       pronto em 8 pedaços de 4.000 caracteres — em vez de
       recalcular a conversão geométrica 8 vezes por linha, como
       na versão anterior deste script. Isso reduz em até 8x o
       trabalho do Oracle nessa etapa, que é a mais custosa do lote.
       -------------------------------------------------------------- */

    proc sql;

        connect using ORASIG;

        create table work.glebas_lote_atual as

        select *

        from connection to ORASIG
        (
            select
                nr_utzo_ger,
                sg_sis_utzo_ger,
                cd_obj_espa,
                cd_obj_espa_glba,
                nr_seql_cptd_bnfc,
                nr_bnfc_srf,
                nm_glba,
                tx_dcr_glba,
                nr_tam_area_glba,
                cd_umd_area_glba,
                srid,

                dbms_lob.substr(wkt_completo, 4000, 1)
                    as wkt_1,

                dbms_lob.substr(wkt_completo, 4000, 4001)
                    as wkt_2,

                dbms_lob.substr(wkt_completo, 4000, 8001)
                    as wkt_3,

                dbms_lob.substr(wkt_completo, 4000, 12001)
                    as wkt_4,

                dbms_lob.substr(wkt_completo, 4000, 16001)
                    as wkt_5,

                dbms_lob.substr(wkt_completo, 4000, 20001)
                    as wkt_6,

                dbms_lob.substr(wkt_completo, 4000, 24001)
                    as wkt_7,

                dbms_lob.substr(wkt_completo, 4000, 28001)
                    as wkt_8

            from
            (
                select
                    trim(utz.nr_utzo_ger)
                        as nr_utzo_ger,

                    utz.sg_sis_utzo_ger
                        as sg_sis_utzo_ger,

                    utz.cd_obj_espa
                        as cd_obj_espa,

                    glba.cd_obj_espa_glba
                        as cd_obj_espa_glba,

                    glba.nr_seql_cptd_bnfc
                        as nr_seql_cptd_bnfc,

                    glba.nr_bnfc_srf
                        as nr_bnfc_srf,

                    glba.nm_glba
                        as nm_glba,

                    glba.tx_dcr_glba
                        as tx_dcr_glba,

                    glba.nr_tam_area_glba
                        as nr_tam_area_glba,

                    glba.cd_umd_area_glba
                        as cd_umd_area_glba,

                    glba.gem_dois_dim_obj_espa.sdo_srid
                        as srid,

                    sdo_util.to_wktgeometry(
                        glba.gem_dois_dim_obj_espa
                    ) as wkt_completo

                from orasig.utzo_ger_obj_neg_crd utz

                inner join orasig.obj_espa_cptd_glba glba

                    on utz.cd_obj_espa=
                       glba.cd_obj_espa_glba

                where trim(utz.nr_utzo_ger) in (
                    &lista_lote.
                )

                and glba.gem_dois_dim_obj_espa
                    is not null
            )
        );

        disconnect from ORASIG;

    quit;

    /*
       Reúne os oito blocos em uma única coluna WKT no SAS.
    */
    data work.glebas_lote_atual;

        length wkt $32767;

        set work.glebas_lote_atual;

        wkt=cats(
            wkt_1,
            wkt_2,
            wkt_3,
            wkt_4,
            wkt_5,
            wkt_6,
            wkt_7,
            wkt_8
        );

        drop
            wkt_1
            wkt_2
            wkt_3
            wkt_4
            wkt_5
            wkt_6
            wkt_7
            wkt_8;

    run;

    /* --------------------------------------------------------------
       10.4. Verificar se a consulta criou a tabela do lote
       -------------------------------------------------------------- */

    %if not %sysfunc(
        exist(work.glebas_lote_atual)
    ) %then %do;

        %put ERR%str(OR): O lote &numero_lote. não gerou tabela de resultado.;
        %put ERR%str(OR): O processamento foi interrompido.;

        %abort cancel;

    %end;


    /* --------------------------------------------------------------
       10.5. Contar o resultado do lote
       -------------------------------------------------------------- */

    proc sql noprint;

        select count(*)

        into :quantidade_resultado trimmed

        from work.glebas_lote_atual;

    quit;


    /* --------------------------------------------------------------
       10.6. Gravar o resultado do lote

       Com USAR_CHECKPOINT=1: grava imediatamente numa área
       permanente (fora da WORK) e marca o lote como concluído.
       Assim, se a sessão cair antes do fim de todos os lotes, uma
       nova execução deste MESMO conteúdo de lista pula os lotes
       já concluídos em vez de refazer tudo. WORK.GLEBAS_WKT é
       reconstruída a partir do checkpoint depois que todos os
       lotes (pendentes) forem processados — ver seção 11.1.

       Com USAR_CHECKPOINT=0: comportamento idêntico ao script
       original (acumula direto em WORK.GLEBAS_WKT, sem retomada).
       -------------------------------------------------------------- */

    %if &usar_checkpoint.=1 %then %do;

        data work.glebas_lote_atual;

            set work.glebas_lote_atual;

            nr_lote=&numero_lote.;

        run;

        /* Remove eventual gravação anterior deste lote (idempotência em caso de retentativa) */
        %if %sysfunc(exist(&checkpoint_dataset.)) %then %do;

            proc sql;
                delete from &checkpoint_dataset.
                where nr_lote=&numero_lote.;
            quit;

        %end;

        proc append
            base=&checkpoint_dataset.
            data=work.glebas_lote_atual
            force;

        run;

/*
   Calcula o datetime antes do INSERT.
   A macro variável conterá o valor numérico SAS.
*/
		%let dthr_checkpoint=%sysfunc(datetime());


		proc sql;

		    delete from &controle_dataset.
		    where nr_lote=&numero_lote.;

		    insert into &controle_dataset.
		        (
		            nr_lote,
		            dthr_processamento
		        )

		    values
		        (
		            &numero_lote.,
		            &dthr_checkpoint.
		        );

		quit;


/*
   Interrompe imediatamente se o registro de controle falhar.
   Sem isso, o lote poderia ser gravado mas não reconhecido
   como concluído na próxima execução.
*/
%if &sqlrc. ne 0 %then %do;

    %put ERR%str(OR): Falha ao registrar o lote &numero_lote. no controle.;
    %put ERR%str(OR): O checkpoint foi preservado para diagnóstico.;

    %abort cancel;

%end;

    %end;

    %else %do;

        %if &numero_lote.=1 %then %do;

            data work.glebas_wkt;

                set work.glebas_lote_atual;

            run;

        %end;

        %else %do;

            proc append
                base=work.glebas_wkt
                data=work.glebas_lote_atual;

            run;

        %end;

    %end;


    %put NOTE: Lote &numero_lote. concluído.;
    %put NOTE: Glebas retornadas = &quantidade_resultado.;
    %put NOTE: ================================================;

%mend processar_lote;


/* ==================================================================
   11. PROCESSAR TODOS OS LOTES

   Com USAR_CHECKPOINT=1, lotes já concluídos em execuções
   anteriores (ver seção 7.1) são pulados.
   ================================================================== */

%macro lote_ja_concluido(numero_lote);

    %if &usar_checkpoint.=1
        and %sysfunc(indexw(&lotes_ja_processados., &numero_lote.)) > 0
    %then 1;
    %else 0;

%mend lote_ja_concluido;


%macro processar_todos_lotes;

    %local lote;

    %do lote=1 %to &total_lotes.;

        %if %lote_ja_concluido(&lote.)=1 %then %do;

            %put NOTE: Lote &lote. já concluído em execução anterior. Pulando.;

        %end;
        %else %do;

            %processar_lote(&lote.);

        %end;

    %end;

%mend processar_todos_lotes;

%processar_todos_lotes;


/* ==================================================================
   11.1 RECONSTRUIR A TABELA CONSOLIDADA A PARTIR DO CHECKPOINT

   Só se aplica com USAR_CHECKPOINT=1. WORK.GLEBAS_WKT passa a
   conter tanto os lotes processados nesta execução quanto os já
   concluídos em execuções anteriores, com o mesmo layout de antes
   (a coluna auxiliar NR_LOTE não é propagada adiante).
   ================================================================== */

%if &usar_checkpoint.=1 %then %do;

    proc datasets library=work nolist nowarn;
        delete glebas_wkt;
    quit;

    data work.glebas_wkt;

        set &checkpoint_dataset.(drop=nr_lote);

    run;

%end;


/* ==================================================================
   12. VALIDAR A TABELA CONSOLIDADA
   ================================================================== */

proc sql noprint;

    select count(*)
        into :total_linhas_resultado trimmed
    from work.glebas_wkt;

    select count(distinct nr_utzo_ger)
        into :total_utilizacoes_encontradas trimmed
    from work.glebas_wkt;

    select count(distinct cd_obj_espa_glba)
        into :total_glebas_distintas trimmed
    from work.glebas_wkt;

    select count(wkt)
        into :total_wkt_preenchidos trimmed
    from work.glebas_wkt;

quit;


%put NOTE: ================================================;
%put NOTE: RESULTADO CONSOLIDADO;
%put NOTE: Linhas retornadas = &total_linhas_resultado.;
%put NOTE: Utilizações encontradas = &total_utilizacoes_encontradas.;
%put NOTE: Glebas distintas = &total_glebas_distintas.;
%put NOTE: Geometrias WKT preenchidas = &total_wkt_preenchidos.;
%put NOTE: ================================================;


/* ==================================================================
   13. CRIAR O CONTROLE FINAL
   ================================================================== */

proc sql;

    create table work.controle_final as

    select
        lista.nr_utzo_ger,

        count(resultado.cd_obj_espa_glba)
            as quantidade_registros,

        count(
            distinct resultado.cd_obj_espa_glba
        )
            as quantidade_glebas_distintas,

        case

            when count(
                resultado.cd_obj_espa_glba
            )=0
                then 'NAO_ENCONTRADA'

            when count(
                distinct resultado.cd_obj_espa_glba
            )>1
                then 'MULTIPLAS_GLEBAS'

            else 'ENCONTRADA'

        end
            as situacao length=20

    from work.lista_utilizacoes_validas as lista

    left join work.glebas_wkt as resultado

        on strip(lista.nr_utzo_ger)=
           strip(resultado.nr_utzo_ger)

    group by
        lista.nr_utzo_ger

    order by
        lista.nr_utzo_ger;

quit;


/* ==================================================================
   14. RESUMIR O CONTROLE FINAL
   ================================================================== */

proc sql noprint;

    select count(*)
        into :total_encontradas trimmed

    from work.controle_final

    where situacao='ENCONTRADA';


    select count(*)
        into :total_nao_encontradas trimmed

    from work.controle_final

    where situacao='NAO_ENCONTRADA';


    select count(*)
        into :total_multiplas trimmed

    from work.controle_final

    where situacao='MULTIPLAS_GLEBAS';

quit;


%put NOTE: ================================================;
%put NOTE: CONTROLE FINAL;
%put NOTE: Utilizações válidas = &quantidade_valida.;
%put NOTE: Utilizações encontradas = &total_encontradas.;
%put NOTE: Utilizações não encontradas = &total_nao_encontradas.;
%put NOTE: Utilizações com várias glebas = &total_multiplas.;
%put NOTE: ================================================;


/* Exibe apenas situações que exigem conferência */

%if &total_nao_encontradas. > 0
    or &total_multiplas. > 0
%then %do;

    proc print
        data=work.controle_final
        (
            where=(
                situacao ne 'ENCONTRADA'
            )
        )
        noobs;

        var
            nr_utzo_ger
            quantidade_registros
            quantidade_glebas_distintas
            situacao;

        title "Utilizações que exigem conferência";

    run;

    title;

%end;


/* ==================================================================
   15. EXPORTAR A TABELA CONSOLIDADA PARA CSV
   ================================================================== */

/* Garante o formato de exportação do WKT sem limite de 4.000 caracteres.
   PROC DATASETS MODIFY só altera o metadado (formato) da tabela já
   existente, em vez de copiar as ~116 mil linhas para uma segunda
   tabela (WORK.GLEBAS_WKT_EXPORTACAO) só para isso — evita duplicar
   em disco o conteúdo inteiro de WORK.GLEBAS_WKT nesta etapa. */
proc datasets library=work nolist;

    modify glebas_wkt;

    format wkt $32767.;

run;

quit;


/* O CSV não é gravado no servidor: a plataforma devolve WORK.GLEBAS_WKT
   e WORK.CONTROLE_FINAL para a tela, com download em CSV. */


/* ==================================================================
   LIMPEZA DAS TABELAS INTERMEDIÁRIAS
   ================================================================== */

proc datasets
    library=work
    nolist
    nowarn;

    delete
        lista_utilizacoes
        lista_utilizacoes_unicas
        lista_utilizacoes_validas
        lista_utilizacoes_invalidas
        lista_utilizacoes_lotes
        glebas_lote_atual;

quit;


/* ==================================================================
   LIMPEZA DO CHECKPOINT (execução concluída com sucesso)

   Como o processamento terminou e o CSV já foi gerado, o
   checkpoint desta lista não é mais necessário. Se o script for
   interrompido ANTES de chegar aqui, o checkpoint permanece na
   pasta para permitir retomada na próxima execução.
   ================================================================== */

%if &usar_checkpoint.=1 %then %do;

    /* ANLTRAB, e nao CHKPT: os dois apontam para a mesma pasta, mas a
       trava do executor reconhece o nome da area da plataforma, nao um
       apelido local. Nomear a area de verdade e mais honesto do que
       ensinar a trava a aceitar apelidos - apelido qualquer programa
       inventa. */
    proc datasets library=anltrab nolist nowarn;

        delete
            ckp_&assinatura_lista.
            ctl_&assinatura_lista.;

    quit;

    libname chkpt clear;

%end;


/* ==================================================================
   16. MENSAGEM FINAL
   ================================================================== */

%put NOTE: ================================================;
%put NOTE: PROCESSAMENTO CONCLUÍDO;
%put NOTE: Saídas: WORK.GLEBAS_WKT e WORK.CONTROLE_FINAL;
%put NOTE: A plataforma devolve as duas para a tela.;
%put NOTE: ================================================;
