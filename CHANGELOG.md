# Histórico de versões

A versão em uso aparece no rodapé da barra lateral e vem de `nucleo/versao.py`.
Cada versão tem uma tag `v<versão>` no Git.

## 1.8.9 — 2026-12-23

- **Nova análise pela captura, por proposta ou operação.** Além do número
  único, o portal aceita a proposta, a operação COP ou a operação XER com a
  agência. Um passo novo, "Achar o número único", vai ao DB2 do COP pelo
  caminho que a prova 0.6.9 mapeou (`TCOP183`, `TCOP100` e, no XER,
  `VRC_OPR_ITEM_PPTO`) e segue a captura com o número achado. A tela mostra o
  que foi achado: proposta, operação, agência e situação da proposta.
- Proposta ainda sem número único, ou que leva a mais de um, para a captura com
  o motivo: a análise de desclassificação precisa da operação formalizada.

## 1.8.8 — 2026-12-23

- Prova da gleba 0.6.10: na etapa 14, o apelido das colunas de número longo
  saía colado ao nome (`ASNRO_UNIC_OPR`), e a busca pelo número único aparecia
  com 0 linhas embora tivesse achado.
- O resultado da 0.6.9 fica no PLANO: o mapa da busca pela proposta e pela
  operação.

## 1.8.7 — 2026-12-23

- A prova da gleba (0.6.9) ganha a etapa 14: como achar a operação sem o
  número único, que só existe depois da formalização. Lê o catálogo de
  `DB2COP.TCOP183` (proposta) e `DB2COP.TCOP100` (operação), procura os casos
  da prova nelas pela proposta, pela operação e pelo número único, e diz em
  que colunas cada número aparece. Conta também quantas propostas da
  `RESULTS.TCOP183_TXT` estão sem número único.
- A captura do portal não roda essa etapa de diagnóstico.

## 1.8.6 — 2026-12-23

- **Relatório para QR** na tela Executar modelo: modelo, versão, tempo, cada
  etapa com situação, segundos e linhas, a contagem de cada saída ao lado da
  referência e as contagens das colunas de situação (ENCONTRADA,
  NAO_ENCONTRADA…). Nenhuma linha de dado vai junto. Serve para qualquer modelo.
- Captura Audit 2.0.0 rodada no banco: 16 operações, 7 etapas em 38,3 s (o
  Enterprise Guide levou 2 h 29 min); as 19 utilizações encontradas no Oracle.

## 1.8.5 — 2026-12-23

- A dependência vem com a UF: "2009 – Correntina – BA". A prova da gleba (0.6.8)
  lê também `END_SIGL_UF` de `DB2MCI.TAB_DEPENDENCIA`.

## 1.8.4 — 2026-12-23

- O nome da dependência vem de `DB2MCI.TAB_DEPENDENCIA` (prova 0.6.7). Quando o
  prefixo tem também uma linha `SAA-<nome>` (posto de atendimento eletrônico),
  fica o outro nome; o SAA só aparece se for o único.

## 1.8.3 — 2026-12-23

- A prova da gleba (0.6.7) tenta primeiro `DB2MCI.TAB_DEPENDENCIA`, achada pelo
  analista, só com o nome vigente: `DTA_ENCERRAMENTO` em 31/12/9999.

## 1.8.2 — 2026-12-23

- A prova da gleba (0.6.6) procura o nome da dependência em quatro cópias da
  tabela de dependências que o dicionário de dados mostra em schemas que a chave
  já lê: `DB2COP.TB_DEPENDENCIA`, `DB2MCO.TB_DEPENDENCIA___B`,
  `DB2MCI.DEPENDENCIA` e `DB2RCO.DEPE`. As colunas do prefixo e do nome são
  escolhidas pelo catálogo. As tabelas do MST, sem permissão, ficam só no
  catálogo.

## 1.8.1 — 2026-12-23

- **Captura Audit 2.0.0** (modelo `audit_captura`), convertida do
  `audit_captura_dados_atualizado.egp`. O projeto do Enterprise Guide levou
  2 h 29 min para 24 operações, porque trazia tabelas inteiras do DB2
  (`END_CLI`, `CTR_OPR`, `CLIENTE`, `TCOP117`) para juntar no SAS. O modelo
  agora lê só as linhas das operações pedidas, por SQL direto ao banco.
- Etapa nova no modelo: a gleba de cada utilização no Oracle SIGRO, com área e
  geometria (WKT), vinda do GerarGlebas. O espaço no fim de cada fatia do WKT
  agora é preservado.
- O SQL completo do `.egp`, na ordem e com o tempo de cada tarefa, fica em
  `modelos/audit_captura/original/egp_atualizado.sas`, sem senhas.
- Portal: nas mensagens do RCO, o CAR vai numa linha própria e não quebra mais.

## 1.8.0 — 2026-12-22

Pareceres, captura no portal:

- **Nova análise pela captura.** Em Minhas análises, digite o número único, o CAR
  novo da defesa (se houver), a chave e a senha do SAS. O portal roda a captura,
  mostra o tempo de cada etapa e abre a análise. Não precisa mais gerar o arquivo
  do caso no app e soltá-lo no portal, mas esse caminho continua valendo.
- A senha do SAS só abre a sessão: não fica no portal nem em disco. A do Oracle
  SIGRO é a salva em Configurações.
- Uma etapa que falha não impede o caso. O que ela traria fica como pendência.
- **Capturar de novo**, na Análise individual, refaz a captura do mesmo número
  único, por exemplo com o CAR novo que a defesa trouxe depois.

## 1.7.1 — 2026-12-22

Pareceres:

- A prova da gleba (0.6.5) corrige a identificação: o número da operação vem da
  desclassificação, o sistema (COP ou XER) vem do condutor da cédula, e o nome da
  dependência vem do cadastro do MST. Quando a agência mudou depois da
  contratação, a de origem aparece junto.
- A etapa da identificação deixou de varrer o catálogo inteiro do DB2. Na 0.6.4
  ela levava quase 2 minutos.

## 1.7.0 — 2026-12-22

Pareceres, ajustes do primeiro uso:

- **Número único, operação e dependência.** O topo da análise mostra a
  dependência (prefixo e nome), o número único, a operação (COP, ou XER com o
  prefixo da agência) e a referência Bacen, com botão de copiar. A lista, o
  parecer e a prancha também.
- A prova da gleba (0.6.4) procura o prefixo e o nome da dependência e traz a
  operação do COP ou do XER.
- Motivo, tipo e estado da desclassificação aparecem com o texto: "999 – Outros",
  "4 – Desclassificação acatada".
- Os painéis da análise viraram cards, todos à vista. O checklist tem filtros por
  situação, com contagem.
- Mensagens do RCO: o número da mensagem, a data e hora, o CAR e a gleba em
  destaque; tipo e estado menores, à direita.
- Mapas: a prancha ocupa a largura da tela. Linhas mostram a distância entre os
  pontos mais próximos da gleba e dos CARs, e uma seta o deslocamento do CAR.
- No Word, a prancha vai numa página deitada.

## 1.6.0 — 2026-12-22

Pareceres, etapa 1, caso real:

- A prova da gleba (0.6.3) acha o CAR pela operação: o de hoje e o de cada
  mensagem do RCO. Não é mais preciso digitar o CAR. O digitado continua valendo
  e soma.
- No portal, a tela **Parecer** ganha o painel **Caso real**. Ele mostra o tempo de
  trabalho em cada tela, contado só com a aba em uso, e guarda a estimativa do
  jeito de hoje e as anotações do analista.
- **Relatório em QR** leva o tempo e as contagens do caso, sem texto do parecer
  nem nomes. O roteiro está em `propostas/pareceres/CASO_REAL.md`.
- Quando o PDF não sai, o motivo fica no histórico.

## 1.5.1 — 2026-12-22

Pareceres:

- A prova da gleba (0.6.2) busca a geometria em duas consultas curtas. Na
  0.6.1, a etapa 12 levava 25 dos 28 minutos, porque o Oracle relia as
  geometrias para cada fatia possível (250 vezes).
- Uma geometria com mais de 4.000 caracteres não chega mais emendada errada
  quando uma fatia termina em espaço.

## 1.5.0 — 2026-12-22

Pareceres, etapa 1, Word e PDF:

- Na tela **Parecer**, os botões **Word** e **PDF** funcionam. O documento sai em
  A4 retrato, com logotipo, classificação `#interna`, título pelo entendimento,
  dados da operação, seções, medidas e figuras com legenda. O rodapé diz que é
  minuta. O que falta preencher sai marcado em amarelo.
- O arquivo não leva o nome de quem gerou, nem nas propriedades. O Word também é
  instruído a não gravar o nome quando o analista editar e salvar.
- O PDF é convertido do mesmo Word: pelo LibreOffice, se houver, ou pelo Word da
  máquina. Sem nenhum dos dois, a tela abre a impressão da folha para salvar como PDF.

## 1.4.1 — 2026-12-22

Pareceres:

- A prova da gleba (0.6.1) fica bem mais leve. As consultas de diagnóstico já
  respondidas saíram, e a sobreposição só cruza as versões do CAR que o parecer
  usa. O relatório passa a mostrar o tempo de cada etapa e o total.
- Quando a data da formalização cai num intervalo sem versão do CAR, o caso usa a
  versão anterior mais próxima e avisa.
- A situação "Cancelad", cortada pelo Oracle, aparece como "Cancelado".

## 1.4.0 — 2026-12-21

Pareceres, etapa 1, mapas:

- A prova da gleba (0.6.0) ganha a etapa 12, que traz a geometria da gleba e
  do CAR (na contratação, hoje e o CAR novo) do Oracle SIGRO. O WKT vem em
  fatias, sem o teto de 32 mil caracteres. Exige a senha do Oracle.
- O caso leva essa geometria (contrato 1.1). Em **Caso para o parecer** dá
  para apontar o CAR novo da defesa entre os CARs da captura.
- Uma mensagem respondida com erro pelo Bacen (estado 5) agora aparece como tal
  no aviso do caso: a alteração não entrou.

## 1.3.0 — 2026-12-21

Pareceres, etapa 1:

- Depois de executar a prova da gleba, a tela **Executar modelo** oferece
  **Caso para o parecer**: escolha a operação e baixe o arquivo do caso (JSON).
  Ele traz o valor, a fonte e a data de cada campo, as mensagens do RCO com o
  CAR e a gleba de cada uma, as glebas com a área dentro do CAR e as versões do
  CAR. O que não veio aparece como pendência, e os pontos a conferir, como aviso.
- O arquivo tem dados de cliente. Fica na máquina do banco e não sai por QR code.

## 1.2.3 — 2026-12-17

Criar modelo:

- Corrige o erro `novo_id cannot be modified` ao clicar em **Reabrir**. Um clique
  basta.
- Autorizar a substituição de um modelo não vale mais para o próximo que for aberto.
- Depois de salvar, o modelo seguinte começa sem os filtros do anterior.
- Reabrir um modelo não mostra mais a amostra do anterior.
- Reabrir um modelo cujas tabelas ainda não foram lidas nesta máquina não apaga
  mais as ligações entre elas.

## 1.2.2 — 2026-12-17

- Corrige o `KeyError: 'name'` ao abrir uma tabela cuja lista de colunas foi
  guardada vazia por uma versão antiga. Ela volta a aparecer como não lida.
- Tabela sem nenhuma coluna mostra uma explicação.
- Os botões de reler mostram a mensagem do servidor quando a leitura falha, em vez
  de um erro de programa.

## 1.2.1 — 2026-12-17

- Se a plataforma for atualizada enquanto está aberta, ela pede para fechar e
  abrir de novo, em vez de mostrar um erro de programa.

## 1.2.0 — 2026-12-16

- **Histórico**, nova aba do Explorador de Dados: cada consulta ao SAS, Oracle ou
  Hive, cada amostra e cada execução de modelo fica registrada, inclusive as que
  deram erro. Dá para procurar, ver o SQL, rodar de novo e apagar.
- Guarda a consulta, nunca o resultado. Fica em
  `%LOCALAPPDATA%\ANALISA\historico.jsonl`, em texto puro, com as 1.000 mais
  recentes. O código da aba Executar SAS não é registrado.

## 1.1.1 — 2026-12-16

- A situação da conexão (usuário, servidor e conjunto) fica fixa no rodapé da
  barra lateral.

## 1.1.0 — 2026-12-16

**Três seções na barra lateral**, no lugar do formulário único de conexão:

- **Configurações**: servidor, conjunto de libraries, área de trabalho e conexões
  opcionais. Fica salvo na máquina ao conectar ou em "Salvar configurações", e
  pode ser editado a qualquer momento.
- **Conecta Banco de Dados**: só Usuário e Senha (Chave F / Sisbb). Na aba "SQL e
  modelos" dá para ler, mesmo sem conexão, os programas usados para conectar, as
  consultas do Explorador e os `.sas` dos modelos.
- **Explorador de Dados**: o antigo "ANALISA · Explorer SAS", com as mesmas abas.

**O que muda no uso**

- As senhas das conexões opcionais passam a ser gravadas, cifradas pelo Windows
  para o usuário que as digitou. A senha Sisbb continua não sendo salva.
- O aplicativo passa a atender só a própria máquina (`localhost`). Quem abria pelo
  IP de outro computador deixa de conseguir.
- Streamlit mínimo: 1.39. Rode `atualizar.bat`.

## 1.0.0 — 2026-09-15

Primeira versão numerada, correspondente ao que já estava em uso: exploração de
libraries, Oracle e Hive, dicionário de dados, criação e execução de modelos,
exportação em partes.
