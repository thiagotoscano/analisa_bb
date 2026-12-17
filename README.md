# ANALISA

Plataforma em Python/Streamlit para explorar, consultar e automatizar análises
sobre os dados do SAS — sem depender do Enterprise Guide e sem senha em código.

Três coisas que ela faz, em ordem de quem chega:

**Explorar.** Conecta ao servidor SAS, atribui as libraries, e deixa navegar por
library → tabela → coluna, com filtros tipados e extração. O catálogo fica em
cache no disco, então reconectar não custa nada.

**Entender.** Um dicionário de dados com 5.976 verbetes — entidade, descrição e
tipo de visão, exportados dos Metadados de Modelos — mostra o que cada tabela é,
e permite procurar por assunto em vez de por nome.

**Automatizar.** Uma consulta útil vira **modelo**: um contrato versionado que
outra pessoa executa amanhã, com os parâmetros pedidos num formulário. Modelos
podem ser escritos à mão ou montados na tela.

## As três seções

| Seção | Para quê |
|---|---|
| **Configurações** | Servidor, conjunto de libraries, área de trabalho e conexões opcionais. Preenche-se uma vez; fica salvo na máquina |
| **Conecta Banco de Dados** | Usuário e senha (Chave F / Sisbb), e a consulta aos SQL e modelos que a plataforma executa |
| **Explorador de Dados** | Libraries, consulta, criação e execução de modelos, histórico, arquivos, SAS e log |

A versão aparece no rodapé da barra lateral; o que mudou em cada uma está no
[CHANGELOG.md](CHANGELOG.md).

## Instalação

Está em **[INSTALAR.md](INSTALAR.md)**, que cobre os dois casos: máquina que
alcança o GitHub e máquina onde o proxy do banco o bloqueia. Em resumo:

```bat
git clone https://github.com/thiagotoscano/analisa_bb.git ANALISA_BB
cd ANALISA_BB
atualizar.bat
run_app.bat
```

`atualizar.bat` também é como se atualiza depois: ele faz o `pull` e acerta as
dependências, que é a parte que costuma ficar para trás.

## Servidores e conexões

| O quê | Onde |
|---|---|
| Workspace Server | `SASApp_ANL08` — `sasanlapp8.intranet.bb.com.br:8591` |
| `SASApp_ANL06` | em construção: o endpoint IOM nunca foi levantado |

A porta `8561` do perfil `SASANALITICO` é do Metadata Server, não do Workspace.

As libraries vêm de arquivos `.sas` versionados em `sas/libnames/`, escolhidos
em **Configurações** — acrescentar um conjunto é copiar um arquivo para a pasta, não
mexer em código:

- `padrao_dirag.sas` — 76 librefs, sem senha
- `audit_minimo.sas` — 9 librefs, para trabalhar só no modelo Audit

Cada library é atribuída **uma por vez** e conferida com `libref()`. Falha
parcial é o caso normal — as permissões variam por pessoa — e o resultado é um
relatório por libref, em vez de um sucesso ou fracasso global.

As conexões que exigem credencial própria ficam em
`conexoes_opcionais.sas.tmpl`, montadas em tempo de execução: `DB2I1481`,
`EXPORTA`, `SILO`, `ORASIG` (Oracle) e `HIVEM4E` (Hive, por ticket Kerberos).
Bloco sem o que preencher não é gerado, e portanto nem aparece no log.

## Oracle: o que a LIBNAME não traz

A coluna `OG_CAR` de `ORASIG.CAR_ORG_EXNO` é `MDSYS.SDO_GEOMETRY`. O SAS/ACCESS
não representa tipo de objeto e **omite a coluna** — sem erro e sem nota no log.
Quem olha só pelo `PROC CONTENTS` conclui que o dado não existe.

Por isso a aba de dados lê o catálogo do próprio Oracle (`ALL_TAB_COLUMNS`),
marca o que não atravessa e oferece a consulta por pass-through, que converte a
geometria para WKT dentro do banco.

A conversão vem em **oito fatias de 4.000 caracteres**, reunidas no SAS: o SQL
do Oracle não devolve `VARCHAR2` maior que 4.000 bytes, e pedir 32.767 de uma
vez não traz o WKT inteiro. Foi o programa Baixar Glebas, que já rodava em
produção, que ensinou isso à plataforma.

## Modelos

Um modelo é uma pasta em `modelos/` com um `modelo.yaml` e os `.sas` das etapas.
O executor roda as etapas na ordem topológica declarada, para no primeiro `ERROR`
e registra duração e linhas de cada uma.

| Modelo | O que faz |
|---|---|
| `audit_captura` | Seis etapas encadeadas: proposta, imóvel/CAR, itens, ATNI e glebas, para laudos Audit |
| `baixar_glebas` | Glebas com geometria WKT, em lotes, com retomada |
| `consulta_car` | Versões de um CAR, direto do Oracle |

Parâmetro escalar vira macro variável tipada; **lista vira dataset em WORK**, e o
SQL junta contra ele — nunca um `IN (&lista)` concatenado, que estoura o limite
de macro variável e abre injeção pelo formulário.

Na aba **Criar modelo**, uma consulta montada na tela — tabelas, junções,
filtros — vira modelo publicado. Cada filtro pode ser fixo ou **ajustável**, e o
ajustável vira campo do formulário de quem executar.

## Consultas longas e downloads grandes

Uma extração de milhões de linhas leva uma a duas horas, e `WORK` morre com a
sessão. Informando uma **área de trabalho** em Configurações — uma pasta do
servidor onde você escreve — duas coisas passam a existir:

- **retomada**: cada lote concluído é gravado, e reexecutar pula o que já ficou pronto;
- **download em partes**: o resultado é exportado em CSVs de tamanho escolhido e
  baixado um a um, podendo parar hoje e continuar amanhã.

Sem área informada, tudo funciona como antes — só sem essas duas.

## Formatos de saída

Todo download escolhe entre **CSV brasileiro** (`;` e vírgula decimal, abre no
Excel em português sem diálogo de importação) e **CSV internacional** (`,` e
ponto, que é o que pandas e R esperam). Os dois com BOM, senão o Excel lê UTF-8
como ANSI e todo acento se perde.

Quando o resultado tem geometria em WKT, um botão confere a qualidade antes do
download: se o texto está inteiro, se os anéis fecham, se as coordenadas caem no
Brasil. Não valida topologia — e a tela diz isso.

## Estrutura

```
app.py                     interface Streamlit
nucleo/
  versao.py                numero da versao
  configuracoes.py         configuracoes salvas na maquina, senhas cifradas
  historico.py             consultas feitas, sem os resultados
  acervo_sql.py            os programas mostrados em "SQL e modelos"
  libnames.py              atribuicao individual + relatorio por libref
  catalogo.py              inventario, tabelas, colunas, contagem, extracao
  cache.py                 catalogo em disco, datado
  metadados.py             dicionario de dados (entidade, descricao, tipo de visao)
  consulta.py              filtros tipados e montagem segura do WHERE
  juncao.py                consulta com varias tabelas
  oracle.py                catalogo e pass-through do Oracle, incluindo geometria
  geometria.py             conferencia de WKT antes do download
  modelo.py                contrato de um modelo
  parametros.py            conversao e materializacao dos parametros
  executor.py              execucao etapa a etapa, com as travas
  rascunho.py              consulta da tela vira modelo publicado
  area.py                  area persistente: retomada e exportacao em partes
  exportacao.py            formatos de arquivo
  arquivos.py              navegacao pelo filesystem do servidor
modelos/                   os modelos publicados
sas/libnames/              conjuntos de libnames, versionados
METADADOS/                 CSVs do dicionario de dados
diagnostico/               verificacao de ambiente e evidencias
infra/                     servidor da area: acesso, e no futuro Docker
testes/                    364 testes
```

## Testes

```bat
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest testes -q
```

Não são cosméticos. Vários existem porque o defeito **aconteceu**: o filtro
promovido a parâmetro que era descartado em silêncio, o alias reaproveitado que
apontava para outra tabela, o booleano que voltava do cache como a palavra
`"False"`, a library vazia que derrubava a aba inteira.

Um deles é estático: `test_app_ordem.py` lê o `app.py` com `ast` e confere que
toda função usada por uma aba foi definida acima dela. `app.py` é um script, e
função definida depois do ponto onde a aba é desenhada não existe ainda — erro
que só aparece no clique de quem está conectado.

## Diagnóstico

```powershell
Test-NetConnection sasanlapp8.intranet.bb.com.br -Port 8591
```

Se a porta não responde, o problema é rede, VPN ou firewall — não o Python.

```bat
python diagnostico\ambiente.py        :: Python, Java, JARs IOM, DNS e TCP
python diagnostico\conexao.py         :: abre uma sessao real
python diagnostico\libnames_audit.py  :: as fontes do modelo Audit resolvem aqui?
```

## Segurança

Este repositório é **privado**, e deve continuar: mesmo sem senhas, ele revela
topologia de rede interna e a estrutura dos schemas.

**Nenhuma senha vive no código.** A do SAS (Sisbb) é pedida a cada conexão e
existe só na memória da sessão. As das conexões opcionais ficam em
`%LOCALAPPDATA%\ANALISA\configuracoes.json`, fora do repositório, cifradas pela
DPAPI do Windows: só abrem no usuário do Windows que as gravou. Isso protege o
arquivo, não uma sessão do Windows já comprometida.

**O histórico de consultas é texto puro.** Fica em `historico.jsonl`, na mesma
pasta, e não guarda resultados; mas os filtros fazem parte da consulta e podem
conter CPF ou número de operação. Apaga-se pela aba Histórico.

**O app atende só a própria máquina** (`.streamlit/config.toml`). As configurações
são de quem roda o processo; antes de servir várias pessoas num servidor, elas
precisam passar a ser por usuário.

`PROJETOS_SAS/` está no `.gitignore` e não deve ser versionada. Arquivos `.egp`
do Enterprise Guide são ZIPs com senhas em texto e em `{SAS002}` — que é
reversível com `PROC PWENCODE`, não criptografia. Antes de reaproveitar SAS
vindo de um `.egp`, troque toda senha por `CONNECT USING` sobre uma LIBNAME, ou
por `AUTHDOMAIN`.

Modelo publicado não escreve fora de `WORK` e da área de trabalho da plataforma.
A trava mira o **escopo**, não o comando: limpar tabela temporária é trabalho
normal; mexer em library corporativa, não.

## O que ainda não foi validado

Honestidade sobre o estado: parte do que está aqui nunca rodou contra o servidor.
Os modelos `consulta_car` e `baixar_glebas` foram convertidos do Enterprise Guide
e testados sem SAS — a lógica está coberta por testes, o caminho até o banco não.
Os `avisos:` de cada `modelo.yaml` dizem o que falta conferir em cada um.
