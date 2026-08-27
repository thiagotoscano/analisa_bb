# SAS ANL08 Explorer

Aplicativo Python/Streamlit para conectar ao `SASApp_ANL08` via SASPy/IOM, executar o programa equivalente ao **THIAGO LIBNAMES** e navegar por libraries, tabelas, colunas e diretórios do servidor SAS.

## Endpoint utilizado

- Workspace/App Server: `SASApp_ANL08`
- IOM host: `sasanlapp8.intranet.bb.com.br`
- Host efetivo da sessao (retornado por `&SYSHOSTNAME`): `ppa1sas00041`
- IOM port: `8591`

A porta `8561` do perfil `SASANALITICO` é do Metadata Server e não é usada como porta do Workspace no SASPy.

## Pré-requisitos no Windows

1. VPN/rede BB ativa.
2. Python 3.11 ou 3.12, preferencialmente 64 bits.
3. Java instalado e comando `java -version` funcionando.
4. SAS Integration Technologies Client ou os JARs IOM necessários ao SASPy.
5. Permissão de rede para `sasanlapp8.intranet.bb.com.br:8591`.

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

## Estrutura

```
app.py                          interface Streamlit
nucleo/
  libnames.py                   atribuicao individual + relatorio por libref
  catalogo.py                   inventario, tabelas, colunas, contagem, extracao
  consulta.py                   filtros tipados e montagem segura do WHERE
  arquivos.py                   navegacao pelo filesystem do servidor
sas/libnames/
  padrao_dirag.sas              76 librefs, sem senha (artefato versionado)
  conexoes_opcionais.sas.tmpl   blocos com senha, montados em execucao
diagnostico/                    scripts de verificacao do ambiente
testes/                         pytest do construtor de filtros
```

O programa de libnames deixou de ser uma lista digitada dentro de um `.py`
e virou um arquivo `.sas` versionado, que gente de SAS consegue ler e editar.
`nucleo/libnames.py` separa o preambulo dos comandos e atribui **um por vez**:
uma library sem permissao nao derruba mais a sessao inteira.

## Testes

```bat
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest testes -q
```

Os testes cobrem a conversao de tipos dos filtros. Nao sao cosmeticos: a
clausula `WHERE` do SAS nao tem parametro ligado, entao a conversao e a
unica defesa contra injecao de codigo no servidor.

## Funcionalidades

- Conectar ao `SASApp_ANL08`.
- Executar automaticamente o programa THIAGO LIBNAMES.
- Listar libraries atribuídas.
- Listar tabelas e views de uma library.
- Consultar colunas de uma tabela.
- Selecionar apenas as colunas necessárias antes de extrair.
- Filtrar por texto, número e data, com os operadores válidos para cada tipo.
- Estimar o volume antes de extrair, com aviso acima de 200 mil registros.
- Visualizar e baixar amostras ou a tabela completa em CSV.
- Listar arquivos e subdiretórios do filesystem remoto.
- Executar código SAS manualmente e consultar o log.

## Diagnóstico de conexão

Teste no PowerShell:

```powershell
Test-NetConnection sasanlapp8.intranet.bb.com.br -Port 8591
```

Se o teste de porta falhar, o problema é rede/VPN/firewall/endpoint e não o código Python.

Os scripts de diagnóstico ficam em `diagnostico/`:

```bat
python diagnostico/ambiente.py    :: Python, Java, JARs IOM, DNS e TCP dos servidores
python diagnostico/conexao.py     :: abre uma sessao real e grava saidas/libraries_anl08.csv
python diagnostico/libnames_audit.py  :: as fontes do modelo Audit resolvem neste servidor?
```

## Segurança

Este repositório deve ser **privado**: mesmo sem senhas, ele revela topologia de rede
interna (hosts, portas, schemas).

A pasta `PROJETOS_SAS/` está no `.gitignore` e **não deve ser versionada**. Arquivos
`.egp` do Enterprise Guide são ZIPs que contêm senhas gravadas em texto e em
codificação `{SAS002}` — que é reversível com `PROC PWENCODE`, não é criptografia.
Antes de reaproveitar SAS vindo de um `.egp`, troque toda senha por `AUTHDOMAIN`
ou por referência ao cofre corporativo.

## Observações

A enumeração de tabelas DB2/PostgreSQL pode ser lenta porque consulta metadados remotos. Comece pelas libraries necessárias, por exemplo `DB2RTA`, e depois selecione a tabela `SIS_PRDC_AGRP`.
