# resultado_teste_libnames_audit

```text
(.venv) PS C:\ANALISA_BB> .venv\Scripts\python.exe diagnostico\libnames_audit.py
<br>
======================================================================
FONTES DO MODELO AUDIT NO SERVIDOR ANL08
======================================================================
Usuario SAS/OMR: f9329741
Senha SAS/OMR:
<br>
Conectando...
SAS Connection established. Subprocess id is 22704
<br>
25         %put ANALISA_HOST=&SYSHOSTNAME; %put ANALISA_VER=&SYSVLONG;
ANALISA_HOST=ppa1sas00041
ANALISA_VER=9.04.01M7P080620
<br>
======================================================================
ATRIBUICAO DAS LIBRARIES
======================================================================
  [OK]     DB2ARG     db2 / DB2SAGRO
  [OK]     DB2COP     db2 / DB2SAGRO
  [OK]     DB2GST     db2 / DB2SAGRO
  [OK]     DB2MCI     db2 / DB2SAGRO
  [OK]     DB2MCO     db2 / DB2SAGRO
  [OK]     DB2OPR     db2 / DB2SAGRO
  [OK]     DB2RCO     db2 / DB2SAGRO
  [OK]     DICRE      /dados/sasdados/dicre/intancredito/intelcredito/publico
  [OK]     RESULTS    /dados/sasdados/paa7ddfb/interno/Results
<br>
======================================================================
LEITURA DAS TABELAS
======================================================================
  [OK]     DB2ARG.MUN
  [OK]     DB2COP.LCZC_GEO_EPRD_OBJ
  [OK]     DB2COP.TCOP142
  [OK]     DB2GST.EXEC
  [OK]     DB2GST.REG_PFSL_EXEC
  [OK]     DB2MCI.BEM
  [OK]     DB2MCI.CLIENTE
  [OK]     DB2MCI.END_CLI
  [OK]     DB2MCI.IMOVEL_RURAL
  [OK]     DB2MCO.TMCO139
  [OK]     DB2MCO.TMCO158
  [OK]     DB2MCO.TMCO424
  [OK]     DB2OPR.CTR_OPR
  [OK]     DB2RCO.CDL_RRL
  [OK]     DB2RCO.MSG
  [OK]     RESULTS.NR_UNCO_OPR
<br>
======================================================================
VEREDITO
======================================================================
Todas as 25 fontes do modelo Audit resolvem em ANL08.
A conversao do modelo pode usar este servidor.
SAS Connection terminated. Subprocess id was 22704
(.venv) PS C:\ANALISA_BB>
```
