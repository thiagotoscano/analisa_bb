# Automação de Extração SAS → Relatório (Banco do Brasil)

## Objetivo

Criar uma aplicação Python que se conecte automaticamente às fontes de dados hoje acessadas via SAS Enterprise Guide, extraia tabelas/atributos, e gere um relatório (dashboard HTML + documento Word/PDF), sem intervenção humana após a etapa inicial de configuração de credenciais. A aplicação vai rodar numa máquina com VPN BB, com acesso à rede interna e ao ambiente SAS.

## Contexto / ambiente levantado até agora

SAS 9 tradicional, acessado hoje via SAS Enterprise Guide. O metadata server é `sasanalitico.intranet.bb.com.br`, porta `8561` (perfil de conexão `SASANALITICO` no EG, autenticação com usuário pessoal, sem IWA).

As bibliotecas SAS (libnames) relevantes incluem várias apontando para DB2 (ex.: DB2AGR, DB2ALS, DB2ANC, DB2APG, DB2ARC, DB2ARG, DB2ARH, DB2BAC, DB2CDR, DB2CFC, DB2I1481, entre outras) e duas apontando para PostgreSQL:

- `EXPORTA`: host `172.20.0.183`, porta `5432`, database `siagro`, schema `bi`, usuário `leitor` (somente leitura).
- `silo`: host `dirag.intranet.bb.com.br`, porta `5432`, database `silo`, schema `bi`, usuário `leitor` (somente leitura).

Para DB2, a conexão hoje é feita via `authdomain=DB2SAGRO` (credencial gerenciada pelo SAS) ou usuário/senha direto; o host/porta reais do servidor DB2 ainda não foram identificados — provavelmente resolvidos por um catálogo DB2/ODBC configurado localmente na máquina que roda o SAS/EG. Vale checar no "ODBC Data Source Administrator" do Windows ou perguntar ao time de infra/DBA.

Acesso à rede interna do BB depende de VPN — o projeto será testado numa máquina que já tem essa VPN configurada.

## Duas rotas de arquitetura possíveis

**Rota A — via SAS (saspy):** conecta ao Workspace Server SAS pela mesma ponte (IOM) que o Enterprise Guide usa, reaproveitando o metadata server acima e as permissões já configuradas nas libnames. Roda o mesmo PROC SQL/data step já usado hoje. Mais simples de manter (nada muda do lado dos bancos), mas depende de a rede permitir a conexão automatizada nas portas de metadata/workspace.

**Rota B — direto nos bancos:** conecta direto no PostgreSQL (`psycopg2`) e no DB2 (`ibm_db` ou `pyodbc` + driver DB2 CLI), pulando o SAS inteiramente. Tende a ser mais rápido, com autenticação padrão usuário/senha, mas depende de a rede alcançar os hosts dos bancos diretamente (não só via SAS) e de a conta `leitor` (ou outra) poder ser usada fora do SAS.

Recomendação: implementar os dois conectores de forma modular (uma interface comum de "fonte de dados"), começando pelo PostgreSQL — Rota B — já que todos os dados de conexão necessários já foram levantados, para validar o pipeline ponta a ponta rapidamente. Completar o conector DB2 assim que o host/porta forem confirmados, mantendo o saspy como fallback caso a Rota B esbarre em política de rede ou segurança.

## Segurança de credenciais — crítico, já que o projeto vai para o GitHub

Nunca commitar usuário, senha ou qualquer segredo no código. Usar um arquivo `.env` (via `python-dotenv`) ou `keyring`/Windows Credential Manager para armazenar credenciais localmente, com o `.env` no `.gitignore` desde o primeiro commit. O repositório deve conter apenas um `.env.example` com os nomes das variáveis, nunca os valores reais. Se possível, usar uma conta de serviço dedicada e somente-leitura (como a `leitor` já usada) em vez de credencial pessoal, para reduzir exposição e facilitar rotação futura. Como o repositório revela topologia de rede interna do banco (hosts, portas, schemas), recomenda-se repositório **privado** no GitHub, mesmo com os segredos fora do versionamento.

## Stack sugerida

Python 3.11+, com `psycopg2-binary` para PostgreSQL, `ibm_db` ou `pyodbc` (+ driver DB2 CLI) para DB2, `saspy` como fallback da Rota A, `pandas` para manipulação dos dados, e `python-dotenv`/`keyring` para credenciais. Para o relatório: geração de dashboard HTML (Plotly ou Chart.js) e documento Word via `python-docx` (ou a skill docx do Claude), com exportação para PDF via `weasyprint` ou pelo próprio Word. O agendamento roda via Windows Task Scheduler, disparando o script Python periodicamente.

## Estrutura de projeto sugerida

```
sas-report-automation/
├── .env.example
├── .gitignore
├── README.md
├── requirements.txt
├── src/
│   ├── config.py          # carrega credenciais/env
│   ├── connectors/
│   │   ├── postgres.py    # Rota B - Postgres
│   │   ├── db2.py         # Rota B - DB2
│   │   └── sas_saspy.py   # Rota A - fallback via SAS
│   ├── extract.py         # queries/tabelas a extrair
│   ├── report/
│   │   ├── dashboard.py   # gera HTML
│   │   └── document.py    # gera Word/PDF
│   └── main.py            # orquestra tudo
└── tests/
```

## Roadmap de implementação

1. Validar conectividade de rede (com a VPN BB ativa) para os hosts do PostgreSQL e para o metadata server SAS, a partir da máquina alvo.
2. Implementar o conector PostgreSQL (Rota B) e testar a extração de uma tabela simples.
3. Levantar host/porta do DB2 (via infra/DBA ou ODBC local) e implementar o conector DB2.
4. Implementar o fallback via saspy (Rota A), caso necessário.
5. Definir com precisão as tabelas/atributos que compõem o relatório final.
6. Construir a geração do dashboard HTML e do documento Word/PDF.
7. Configurar o agendamento (Task Scheduler) e testar a execução ponta a ponta sem intervenção manual.
8. Subir para o GitHub como repositório privado, com `.env` fora do versionamento.

## Prompt pronto para colar no Claude Code

```
Quero iniciar um novo projeto Python chamado `sas-report-automation`. Objetivo:
automatizar a extração de tabelas de bancos PostgreSQL e DB2 (hoje acessados via
SAS Enterprise Guide, ambiente Banco do Brasil) e gerar um relatório automático
(dashboard HTML + documento Word/PDF), sem intervenção humana após a configuração
inicial de credenciais.

Rotas de conexão a suportar (modular, interface comum):
- PostgreSQL direto via psycopg2 (duas bases: EXPORTA/siagro e silo, ambas porta
  5432, schema bi, usuário leitor - somente leitura)
- DB2 direto via ibm_db/pyodbc (host/porta a definir depois)
- Fallback via saspy conectando ao metadata server SAS (IOM), reaproveitando o
  mesmo caminho de autenticação do Enterprise Guide

Requisitos:
- Credenciais via .env (python-dotenv) ou keyring, nunca hardcoded; .env no
  .gitignore desde o primeiro commit; incluir .env.example
- Estrutura de projeto com src/connectors/ (postgres.py, db2.py, sas_saspy.py),
  src/extract.py, src/report/ (dashboard.py, document.py), src/main.py
- requirements.txt com as libs necessárias
- README explicando setup, variáveis de ambiente necessárias e como rodar
- Preparar para rodar via agendador (Windows Task Scheduler) sem interação manual

Comece criando a estrutura do projeto, o .gitignore, o requirements.txt, e o
conector PostgreSQL funcional (com config via .env), deixando os demais
conectores como stubs a implementar.
```
