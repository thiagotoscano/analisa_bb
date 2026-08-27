# SAS ANL08 Explorer

Aplicativo Python/Streamlit para conectar ao `SASApp_ANL08` via SASPy/IOM, executar o programa equivalente ao **THIAGO LIBNAMES** e navegar por libraries, tabelas, colunas e diretórios do servidor SAS.

## Endpoint utilizado

- Workspace/App Server: `SASApp_ANL08`
- IOM host: `ppa1sas00041`
- IOM port: `8591`

A porta `8561` do perfil `SASANALITICO` é do Metadata Server e não é usada como porta do Workspace no SASPy.

## Pré-requisitos no Windows

1. VPN/rede BB ativa.
2. Python 3.11 ou 3.12, preferencialmente 64 bits.
3. Java instalado e comando `java -version` funcionando.
4. SAS Integration Technologies Client ou os JARs IOM necessários ao SASPy.
5. Permissão de rede para `ppa1sas00041:8591`.

> O Enterprise Guide ser 32 bits não obriga o Python a ser 32 bits. Para o método IOM Java do SASPy, prefira Python e Java 64 bits compatíveis.

## Instalação

No Prompt de Comando, dentro da pasta do projeto:

```bat
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Verificação do SASPy

```bat
python -c "import saspy; print(saspy.__version__)"
java -version
```

Se o SASPy informar ausência dos JARs IOM, instale/configure o SAS Integration Technologies Client conforme a política da organização e a documentação do SASPy.

## Execução

```bat
run_app.bat
```

Ou:

```bat
python -m streamlit run app.py
```

## Credenciais

- Usuário e senha SAS são informados apenas na tela e mantidos na memória da sessão.
- `DB2SAGRO` usa o `AUTHDOMAIN` já gerenciado no SAS.
- `DB2I1481`, `EXPORTA` e `SILO` são opcionais. Só serão atribuídos quando senha for informada na tela.
- Nenhuma senha real está incluída no projeto.

## Funcionalidades

- Conectar ao `SASApp_ANL08`.
- Executar automaticamente o programa THIAGO LIBNAMES.
- Listar libraries atribuídas.
- Listar tabelas e views de uma library.
- Consultar colunas de uma tabela.
- Visualizar e baixar amostras em CSV.
- Listar arquivos e subdiretórios do filesystem remoto.
- Executar código SAS manualmente e consultar o log.

## Diagnóstico de conexão

Teste no PowerShell:

```powershell
Test-NetConnection ppa1sas00041 -Port 8591
```

Se o teste de porta falhar, o problema é rede/VPN/firewall/endpoint e não o código Python.

## Observações

A enumeração de tabelas DB2/PostgreSQL pode ser lenta porque consulta metadados remotos. Comece pelas libraries necessárias, por exemplo `DB2RTA`, e depois selecione a tabela `SIS_PRDC_AGRP`.
