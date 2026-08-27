# resultado_teste_validar_audit

```text
(.venv) PS C:\ANALISA_BB> .venv\Scripts\python.exe diagnostico\validar_audit.py --amostra 5
<br>
======================================================================
TESTE DE ACEITE - Captura de dados para laudos Audit v1.0.0
======================================================================
Servidor:  ANL08
Etapas:    6
Saidas:    4
Referencia: {'audit_itens': 77, 'audit_dados_atni': 47, 'audit_imovel_car': 47, 'audit_glebas': 47}
<br>
Usuario SAS/OMR: f9329741
Senha SAS/OMR:
<br>
Conectando...
SAS Connection established. Subprocess id is 9300
<br>
<br>
======================================================================
LIBRARIES
======================================================================
  70 atribuidas, 6 falharam
<br>
======================================================================
PARAMETROS
======================================================================
  5 operacoes lidas de RESULTS.NR_UNCO_OPR
  ATENCAO: amostra reduzida, as contagens nao vao bater.
  n_operacoes=5; p_operacoes: 5 itens
<br>
======================================================================
EXECUCAO
======================================================================
  etapa 1/6: dimensoes...
  etapa 2/6: base...
C:\ANALISA_BB\.venv\Lib\site-packages\saspy\sasioiom.py:1118: UserWarning: Noticed 'ERROR:' in LOG, you ought to take a look and see if there was a problem
  warnings.warn("Noticed 'ERROR:' in LOG, you ought to take a look and see if there was a problem")
<br>
  [OK    ] dimensoes       0.4s         4 linhas
  [FALHOU] base            0.3s         - linhas
            ERROR: Expression using equals (=) has components that are of different data types.
<br>
======================================================================
VEREDITO
======================================================================
A execucao falhou. O modelo nao esta validado.
<br>
etapa base: ERROR: Expression using equals (=) has components that are of different data types.
SAS Connection terminated. Subprocess id was 9300
(.venv) PS C:\ANALISA_BB> .venv\Scripts\python.exe diagnostico\validar_audit.py --guardar
<br>
======================================================================
TESTE DE ACEITE - Captura de dados para laudos Audit v1.0.0
======================================================================
Servidor:  ANL08
Etapas:    6
Saidas:    4
Referencia: {'audit_itens': 77, 'audit_dados_atni': 47, 'audit_imovel_car': 47, 'audit_glebas': 47}
<br>
Usuario SAS/OMR: f9329741
Senha SAS/OMR:
<br>
Conectando...
SAS Connection established. Subprocess id is 37640
<br>
<br>
======================================================================
LIBRARIES
======================================================================
  70 atribuidas, 6 falharam
<br>
======================================================================
PARAMETROS
======================================================================
  218 operacoes lidas de RESULTS.NR_UNCO_OPR
  n_operacoes=218; p_operacoes: 218 itens
<br>
======================================================================
EXECUCAO
======================================================================
  etapa 1/6: dimensoes...
  etapa 2/6: base...
C:\ANALISA_BB\.venv\Lib\site-packages\saspy\sasioiom.py:1118: UserWarning: Noticed 'ERROR:' in LOG, you ought to take a look and see if there was a problem
  warnings.warn("Noticed 'ERROR:' in LOG, you ought to take a look and see if there was a problem")
<br>
  [OK    ] dimensoes       0.3s         4 linhas
  [FALHOU] base            0.3s         - linhas
            ERROR: Expression using equals (=) has components that are of different data types.
<br>
======================================================================
VEREDITO
======================================================================
A execucao falhou. O modelo nao esta validado.
<br>
etapa base: ERROR: Expression using equals (=) has components that are of different data types.
SAS Connection terminated. Subprocess id was 37640
```
