# ANALISA Pareceres: plano de execução

Escrito em 17/12/2026. Complementa a [PROPOSTA.md](PROPOSTA.md), que diz **o que** construir. Este diz **como**, com que
stack, em que ordem e quanto deve custar em tempo e tokens.

**Situação em 23/12/2026:** etapa 0 fechada nos blocos 0.1 a 0.4, depois de sete execuções. Faltam as sondas no servidor
(0.5). Na etapa 1, os blocos 1.1 a 1.5, 1.7 e 1.8 estão feitos; o 1.9 (resumo da operação) e o 1.10 (edição do mapa)
estão no plano, e o 1.6 está pronto para o caso real ([CASO_REAL.md](CASO_REAL.md)). A 0.6.1 levou 28 min, 25 deles na
etapa 12. A 0.6.4 levou 5 min, com a etapa 12 em 11 s. A 0.6.7 (3 min 05 s) achou o nome da dependência em
`DB2MCI.TAB_DEPENDENCIA`. Com o 1.8, a captura roda dentro do portal. A Captura Audit 2.0.0 rodou 16 operações em 38 s.

## Resumo

| | Estimativa |
|---|---|
| Tamanho | 15 a 20 mil linhas, com testes. O ANALISA de hoje tem 16,7 mil |
| Trabalho ativo do Claude | 2 a 7 horas, somadas |
| Tokens escritos | 0,6 a 1,6 milhão |
| Tokens processados, com releituras | 35 a 170 milhões. Mais de 90% é releitura da conversa, a parte mais barata |
| Valor equivalente na tabela da API | US$ 30 a 150 |
| Dias de trabalho em conjunto | 9 a 13, no ritmo em que o ANALISA foi feito, sem contar esperas do banco |

O gargalo não é escrever código. É testar no SAS com caso real, obter certificado e nome do servidor, fechar o checklist
com a área e ter a Diretoria usando. Por isso esses pedidos vêm primeiro. Ver “O que pedir já”.

## De onde saem os números

Medidos nos registros das duas conversas deste projeto que estão nesta máquina, e no Git:

| Trabalho | Tempo ativo | Tokens escritos | Tokens relidos | Equivalente |
|---|---|---|---|---|
| ANALISA, versões 1.1.0 a 1.2.3 (2,4 mil linhas) | 25 min | 89 mil | 8,8 milhões | US$ 9 |
| Esta proposta e as telas, até a redação deste plano | 45 min | 266 mil | 14,6 milhões | US$ 15 |

- Deu 38 tokens por linha entregue no ANALISA. A faixa vai desse valor até o dobro, porque o portal é código novo e exige
  conferir telas.
- O ritmo em dias vem do Git: 16,7 mil linhas em nove dias com commit, já com as idas e vindas ao SAS.
- As conversas de agosto e setembro não estão nesta máquina e não entraram na medição.
- O valor usa a tabela da API para o Opus 5.5, por milhão de tokens: US$ 20 escritos, US$ 8 gravados no cache, US$ 0,20
  relidos. **Em assinatura não há cobrança por token**; o uso conta no limite do plano, que não dá para ver daqui.

## Por etapa

| Etapa | Linhas | Claude, ativo | Tokens escritos | Equivalente | Dias em conjunto |
|---|---|---|---|---|---|
| 0. Prova com casos reais | 0,6 a 0,9 mil | 10 a 40 min | 45 a 135 mil | US$ 3 a 13 | 1 a 2 |
| 1. Parecer individual | 5 a 6,5 mil | 30 min a 2h15 | 190 a 490 mil | US$ 11 a 47 | 3 a 4 |
| 2. Portal e validação | 4,5 a 6 mil | 30 min a 2h05 | 170 a 450 mil | US$ 10 a 44 | 3 |
| 3. Lote | 2,5 a 3,5 mil | 15 min a 1h15 | 95 a 260 mil | US$ 5 a 26 | 1 a 2 |
| 4. Novos modelos | 2 a 3 mil | 15 min a 1h | 75 a 225 mil | US$ 4 a 22 | 1 a 2 |

A etapa 0 é a menos previsível: se a ligação entre operação e gleba não casar, ela cresce e o resto espera.

## Stack

O servidor é SUSE com Python 3.13, systemd e Nginx já instalado. Não acessa PyPI nem GitHub. O app do CAR foi posto lá com
um pacote montado fora, e o portal segue o mesmo caminho.

| Parte | Escolha | Por quê |
|---|---|---|
| Captura | ANALISA atual: Streamlit, saspy, Oracle por pass-through | Já funciona. Ganha só o envio do caso |
| Contrato entre os dois | JSON com esquema e versão, validado com Pydantic | Um arquivo serve para enviar pela rede ou à mão |
| Portal, servidor | FastAPI, Uvicorn, Jinja2 | Páginas simples e envio de imagens, sem ficar preso à tela do Streamlit |
| Portal, telas | HTML, CSS e JavaScript sem framework, a partir de `telas.html` | Visual aprovado. Sem Node nem etapa de compilação |
| Banco | SQLite, com acesso num módulo só | Nada a instalar, e o backup é simples. Trocar por PostgreSQL se houver mais de um servidor ou espera na gravação |
| Arquivos | Pasta no servidor, com nome pelo hash | Evita repetição e mostra se algo foi alterado |
| Mapa e medidas | shapely, pyproj e matplotlib, com `geo.py` e `analise.py` do app do CAR | Área e sobreposição prontas. Falta a distância entre versões |
| SICAR e INCRA | `fontes/` do app do CAR, num pacote comum | Evita a terceira cópia do mesmo código |
| Word | Escrito direto em XML, só com a biblioteca padrão (`portal/documento.py`) | A máquina do banco não tem docxtpl nem python-docx. O `parecer.docx` da área, quando vier, entra como molde |
| PDF | LibreOffice, se houver. Se não, o Word da máquina do analista. Sem nenhum, a impressão do navegador | O PDF sai do mesmo .docx |
| Fila | Tabela no banco e um segundo serviço systemd | Um processo só consulta o SICAR, com ritmo controlado |
| Login | Sessão no servidor e senha com scrypt, a partir do `auth_db.py` do InfoGEO | Faltam perfis, bloqueio e trilha |
| Histórico | Tabela só de acréscimo, com hash encadeado, a partir do `historico.py` do BBDATACUBE | Sustenta a reedição e as restrições |
| Testes | pytest e Chrome sem janela | O mesmo jeito usado nas telas |

Docker fica de fora por ora: o caminho com venv e systemd já foi testado nesse servidor.

## Onde fica o código

No mesmo repositório do ANALISA, para o contrato ser testado dos dois lados de uma vez:

```
analises/reversao_gleba_fora_car/   o modelo de análise (analise.yaml, parecer.docx, textos.yaml)
contrato/                           esquema do caso, usado pelo ANALISA e pelo portal
geobb/                              SICAR, INCRA, área, sobreposição, distância
nucleo/envio.py                     ANALISA monta e envia o caso
portal/                             servidor, telas, fila e testes
portal/deploy/                      serviço, Nginx, pacote offline, backup
```

## O que pedir já

São esperas que não dependem de código. Cada uma trava a etapa indicada.

| Pedido | A quem | Trava |
|---|---|---|
| Nome definitivo do servidor e certificado HTTPS interno | Infraestrutura | Etapa 2 |
| O servidor alcança SAS e Oracle? Tem LibreOffice? Aonde vai o backup? | Infraestrutura | Nenhuma: muda o desenho, não impede |
| Texto oficial da IN BCB 758 | Banco Central, público | Textos do modelo, etapa 1 |
| Itens do checklist e textos-base do primeiro modelo | Área | Fim da etapa 1 |
| Word padrão, com faixa e logo | Área | Etapa 1 |
| Prazo de guarda e acesso entre Gerags a dados de clientes | Responsável por sigilo e LGPD | Uso real da etapa 2 |
| Duas pessoas para testar: um analista e quem valida | Área e Dirag | Pilotos das etapas 1 e 2 |

## Etapa 0: prova com casos reais

Sem telas. Responde se os dados existem e batem.

| Bloco | O que se faz | Com o quê |
|---|---|---|
| 0.1 Operação → gleba | Achar a chave que leva do número de 17 dígitos ao `NR_UTZO_GER`. Com ele, a captura `baixar_glebas` já traz a geometria | SAS, DB2COP, DB2RCO |
| 0.2 CAR na contratação | `consulta_car` passa a aceitar lista e escolhe a versão vigente na data | Oracle SIGRO |
| 0.3 Demais campos | Formalização, desclassificação e motivo, serviço técnico (GST) | SAS |
| 0.4 Comparação | Um relatório por caso: bate, não bate, não veio | Python, shapely |
| 0.5 Sondas no servidor | Rede, LibreOffice, espaço, instalação do pacote offline | Shell |

**Andamento**

- **0.1, 0.2 e parte da 0.4: escritos, sem execução no SAS.** O modelo `modelos/prova_gleba` tem o SQL, e
  `diagnostico/prova_gleba.py` roda tudo e compara com os pareceres.
- **Causa provável das zero linhas.** Na tabela do COP, o “objeto de negócio” pode ser proposta, operação do COP ou
  operação do XER. O Enterprise Guide só tentou a proposta. A prova tenta os quatro números.
- **Segundo caminho.** O RCO liga o número único à utilização (`CDL_RRL` → `MSG` → `LCZC_EPRD_DTNC_MSG`). Veio de um
  programa guardado no `.egp`.
- **Hipótese sobre os dois números do parecer.** “Utilizada” seria o número do uso, e “informada”, o da gleba em si.
- **0.3 preparado.** A prova já traz os nomes das colunas das tabelas de desclassificação e de serviço técnico.

**Primeira execução, 18/12/2026**, com os sete pareceres:

- Os dois caminhos falharam pelo mesmo motivo. Este DB2 usa vírgula decimal, e a lista precisa de vírgula e espaço.
  Corrigido.
- O `RESULTS.TCOP183_TXT` não tem 3 das 7 operações, entre elas as duas de gleba fora do CAR. A cédula do RCO passa a
  ser a fonte do cadastro.
- `DTA_PARA_FORM` não bateu com a data dos pareceres e parece ser a data prevista. A formalização efetiva está em
  `DB2RCO.OPR_NO_BC.DT_FRMZ_OPR`.
- **Hipótese confirmada.** “Gleba utilizada” é o número da utilização, e “informada” é a gleba por trás dela.
- **CAR na contratação.** No caso de abril, a gleba estava 100% dentro do CAR na contratação e está 0% hoje, como diz o
  parecer. No de fevereiro deu 0% nas duas datas. A data usada foi 1º/02/2025, porque a operação não veio; a
  próxima execução usa a data de formalização.
- As colunas mostraram a gleba informada no RCO, a data efetiva, a situação do CAR e o histórico de utilizações. A
  segunda versão da prova usa todas.
- `DB2COP.OPR_RRL_DSCF` e `DB2GST.OPR_FCH_SRVC_TCN` não existem nesses schemas. A desclassificação vem de `DSCL_OPR`.

**Segunda execução, 18/12/2026.** Todas as etapas rodaram.

- **0.1 resolvido pelo RCO.** Do número único, a cédula leva à gleba utilizada e à informada. Bateu nos dois casos de
  gleba fora do CAR.
- **Ref. Bacen** vem da cédula (`CDL_RRL.CD_REF_BC`) e bateu nos sete casos. A do TCOP183 tem 9 dígitos, outro formato.
- **Data:** a emissão da cédula bateu em cinco casos. Em dois, o parecer traz outra data. `OPR_NO_BC` veio vazia. A
  área usa a data de formalização. A terceira versão traz o contrato (`DB2OPR.CTR_OPR`) e diz em que coluna está a
  data escrita no parecer.
- **Desclassificação** veio de `DSCL_OPR` só para as operações do COP, com um dia a mais que a data dos pareceres. As
  do XER não aparecem lá.
- **Situação do CAR** confirma o parecer de CAR cancelado: pendente na contratação, cancelado hoje.
- **Caminho A, pelo COP:** o contrato casou com 160 a 210 objetos de outras operações por caso. Isso gerou 668
  utilizações, 411 mil linhas de sobreposição e um relatório de 75 QR codes. A terceira versão procura só pelo número
  único e pela proposta.
- A sobreposição não foi calculada: passou do limite de linhas, pelo mesmo motivo.
- **0.5 pendente.** Sondas no servidor.

**Decisão, 18/12/2026: data da desclassificação.** O parecer usa `DSCL_OPR.DT_DSCL_OPR`. Conferido no sistema:
`DT_DSCL_OPR` e `DT_ALT_DSCL_OPR` trazem a mesma data, um dia depois da escrita nos pareceres de referência. É
provavelmente o dia em que a desclassificação chegou ao BB. **Ressalva:** se a área pedir a data do fato, o ajuste é
usar D-1 (o dia anterior). Fica num só lugar da montagem do parecer, sem mudar a captura. No caso de julho, a data do
parecer e a da base são iguais. A diferença de um dia não é regra fixa.

**Terceira execução, 18/12/2026.** Todas as etapas rodaram, e o relatório coube em 2 QR codes.

- **0.1 fechado.** O RCO leva às glebas nos sete casos. O COP achou só quatro, pelo número único e pela proposta. O
  RCO fica como fonte, e o COP, como conferência.
- **Gleba dentro do CAR.** Bate com os pareceres:
  - casos de gleba fora do CAR: 100% na contratação e 0% hoje;
  - caso de CAR cancelado: 100% nas duas datas;
  - três favoráveis: 0% hoje, como a observação do GST, “geometria atual do CAR não abrange a gleba”.
- **O que falta para os favoráveis.** Eles se apoiam num **CAR novo**, que não está na operação. Comparam o CAR novo com
  o antigo (98,81% e 100%) e a gleba com o CAR novo (acima de 95%). Falta saber de onde vem o código do CAR novo: do
  serviço técnico (GST) ou da defesa do cliente. É o bloco 0.3.
  - Resposta da área: pode vir da defesa, por e-mail de um técnico, mas pode haver campo na base. A prova 0.4.0 faz
    as duas coisas. Aceita o CAR novo digitado e mede o CAR antigo e a gleba contra ele. Também procura no catálogo
    do DB2 as colunas de CAR ligadas à operação ou à cédula e diz se alguma traz o CAR novo.
  - Falta o dicionário do RCO, que não está em `METADADOS/`.
- **CAR sem versão na contratação.** Num favorável, o CAR informado era o protocolo do CAR novo. Por isso não havia
  versão vigente na data. O próprio parecer explica.
- **Formalização.** A emissão da cédula (`CDL_RRL.DT_EMS`) e `CTR_OPR.DT_FRMZ` trazem a mesma data. Nos casos 1, 2, 3, 6
  e 7 ela bate com o parecer. Nos casos 4 e 5 a data do parecer não aparece em coluna nenhuma.
  - **Caso 5:** o parecer repete a formalização e o estado de condução de outro caso. Parece erro de cópia.
  - **Caso 4:** o parecer repete o serviço técnico e o CAR novo de outro caso.
  - Conferido no caso 5: o Sisbb mostra 03/09/2025 como “Data de emissão”, a mesma da base. O parecer está errado.
  - A data do parecer passa a ser a emissão da cédula (`CDL_RRL.DT_EMS`).
- **Cabeçalho.** Um parecer desfavorável começa com “parecer favorável”. A montagem deve derivar o cabeçalho da
  conclusão, sem campo separado.

**Quarta execução, 21/12/2026.** Todas as etapas rodaram. O dicionário do RCO chegou e entrou em `METADADOS/`.

- **CAR da operação encontrado: `DB2RCO.PRT_BEM.NR_CAR`**, pela cédula (`NR_CAD_CDL_RRL`). É o CAR informado no
  Sicor. Bateu com o CAR do parecer nos cinco casos que o têm no gabarito. Há uma coluna igual em `PRT_BEM_RLCD_MSG`.
  Com isso, o CAR informado deixa de ser digitado.
- **Caso 6 (CAR cancelado):** `PRT_BEM` traz o **CAR novo** do parecer, e não o informado. Ou a operação foi
  alterada depois da defesa, ou o gabarito tem o CAR trocado. Falta conferir no Sisbb.
- **Caso 7:** o gabarito não tem CAR, e a base traz um.
- **Gleba dentro do CAR novo**, nos quatro favoráveis: 99,17%, 100%, 100% e 99,18%. Acima dos 95% dos pareceres.
- **CAR antigo dentro do CAR novo não foi calculado.** O passo 9 descartava todos os pares: a conferência do código
  rodava sem `strip()` sobre uma variável completada com brancos. Corrigido na prova 0.4.1.
- **Origem do CAR novo** continua sem campo na base. Das 43 colunas com CAR no nome, só as duas do `PRT_BEM` cabem um
  código de CAR, e elas guardam o informado. Fora o caso 6, o CAR novo segue digitado, a partir da defesa.

**Quinta execução, 21/12/2026.** O passo 9 rodou: 2.433 linhas.

- O CAR antigo saiu medido contra **várias versões do CAR novo**. O Oracle deixa versões antigas sem fim de
  vigência, e o passo 9 cruzou com todas. Resultado: até nove linhas por caso, de 0% a 100%.
- Os valores que mais se repetem lembram os dos pareceres: 99,17% no caso 3 (o parecer diz 98,81%) e 100% no caso
  5. No caso 6 ficam entre 94% e 0%.
- Corrigido na prova: fica só a versão do CAR novo vigente hoje, a mesma da conta da gleba. Falta rodar de novo
  para ter um número por caso.

**Caso 6, conferido no Sisbb, 21/12/2026.** A operação foi **alterada no Sicor depois da defesa**.

- A mensagem de inclusão do RCO traz o CAR antigo e a gleba utilizada da contratação.
- Depois vieram cinco alterações: quatro pela mensagem COR0005 e uma marcada só como "alteração". O COR0005 não é erro.
  É a mensagem do Sicor para eventos posteriores à contratação: alteração de parcelas, encargos, glebas, dados do
  imóvel e também desclassificação (a fonte é uma busca, ainda sem conferir no catálogo do Bacen).
- Uma das COR0005 e a "alteração" já trazem o **CAR novo**, e a "alteração" troca também a gleba utilizada. A tela
  lista da mais nova para a mais antiga. O número da mensagem começa pela data e hora (AAAAMMDDHHMM), e a ordem sai
  dele. A prova 0.5.0 lê as mensagens (`MSG`) e o CAR de cada uma (`PRT_BEM_RLCD_MSG`).
- O imóvel rural no MCI também já tem o CAR novo.
- Por isso `PRT_BEM.NR_CAR` traz o CAR novo: guarda o estado atual, não o da contratação.
- **Consequência para a prova:** o CAR e a gleba da contratação vêm da mensagem de **inclusão**
  (`PRT_BEM_RLCD_MSG`, por mensagem). E quando a agência altera a operação, o CAR novo aparece na base, nas mensagens
  de alteração.

**Sexta execução (prova 0.5.0), 21/12/2026.** Todas as etapas rodaram.

- As mensagens do RCO batem com o Sisbb. No caso 6, a última mensagem (18/08/2026, COR0001) troca a gleba utilizada.
- **CAR antigo dentro do CAR novo**, agora um número por caso: 99,17% no caso 3, 100% no caso 5 e 93,98% no caso 6.
  O caso 4 não tem versão vigente na contratação. Falta conferir o caso 6 com o parecer.
- A "última versão" do CAR antigo deixa restos de polígono (0,02 e 1,69 ha) e dá 0%. Na montagem do parecer isso
  vira aviso, não resultado.
- **O CAR por mensagem não veio.** `PRT_BEM_RLCD_MSG` voltou vazia pela cédula, embora tenha a coluna
  `NR_CAD_CDL_RRL`.

**Prova 0.5.1: por que o CAR por mensagem não veio.** No passo 11, sem dado novo de cliente no relatório:

- Lê no catálogo as colunas de `PRT_BEM_RLCD_MSG`, `PRT_BEM` e `MSG` e o número de linhas de cada tabela (`CARDF`).
- Conta as linhas das duas tabelas do proprietário e diz se as cédulas da prova cabem na faixa de `NR_CAD_CDL_RRL`.
- Busca as linhas pelo número das mensagens (se houver `CD_MSG`) e pelo CAR: o de `PRT_BEM` e os do gabarito, com e
  sem hífen.
- O relatório descobre sozinho qual coluna casa com o número da mensagem e usa essa coluna para dar o CAR de cada
  mensagem.

**Sétima execução (prova 0.5.1), 21/12/2026.** O CAR por mensagem veio.

- `PRT_BEM_RLCD_MSG` tem 30 milhões de linhas e se liga às mensagens por **`CD_MSG`**. O `NR_CAD_CDL_RRL` dela não é o
  da cédula, e por isso a busca pela cédula voltava vazia. A captura passa a ser `CDL_RRL` → `MSG` →
  `PRT_BEM_RLCD_MSG` pelo `CD_MSG`.
- **CAR na inclusão:** bate com o CAR informado nos seis casos que o têm no gabarito. No caso 7 ele vem da base.
- **Caso 6 confirmado:** a inclusão traz o CAR antigo, e o CAR novo aparece na COR0005 de 22/06/2026 e na mensagem de
  18/08/2026, que troca a gleba.
- **Casos 3 e 4:** duas COR0005 com **estado 5** (23/02 e 17/04/2026) trazem um terceiro CAR, que não é o novo do
  gabarito, e as mensagens seguintes, com estado 4, não o repetem. Falta saber o que é o estado 5, se é mensagem
  rejeitada pelo Bacen. Até lá, o caso mostra o CAR de cada mensagem com o estado ao lado, sem escolher sozinho.
- **0.1 a 0.4 fechados.** Da etapa 0 falta a 0.5, as sondas no servidor, que só travam o PDF e a etapa 2.

**COR0005 no leiaute do Bacen** (DRN COR 5.12, páginas 16 a 18). É a requisição da IF para alterar campos complementares
da cédula: vencimento, liberações, cooperados, **gleba com geometria em WKT** (`WKTPart`), encargos, **proprietário**
(tipo de pessoa, CPF/CNPJ, CIB, SNCR, **número do CAR**, outorga d'água, percentual de preservação), desclassificação
total e parcial, parcelas e bônus. O grupo Proprietário é exatamente a `PRT_BEM_RLCD_MSG`. A COR0001 também traz gleba
em WKT. Para o bloco 1.4, vale procurar no RCO a geometria da gleba por mensagem: daria o mapa da contratação sem
depender do Oracle.

**Prova 0.5.2: o que é o estado 5.** O DRN não trata do estado da mensagem. Esse estado é do RCO (`MSG.CD_EST_MSG`), com
domínio em `DB2RCO.TIP_EST_MSG`. O modelo `.erwin` descreve a tabela, mas não traz os valores. A 0.5.2 lê o domínio, e
o relatório lista os estados e escreve o texto ao lado de cada mensagem. O caso também leva esse texto
(`Mensagem.estado_texto`).

**Estado da mensagem, pelo dicionário do RCO (12/05/2026).** `MSG.CD_EST_MSG` pode ser:

| Código | Estado |
|---|---|
| 1 | Incompleta |
| 2 | Pendente de envio |
| 3 | Pendente de tratamento |
| 4 | Enviada |
| 5 | Respondida |

- "Respondida" só diz que o Bacen respondeu. Não diz se a alteração foi aceita:
  - **caso 6:** a mensagem respondida trazia o CAR novo, e ele ficou na operação (`PRT_BEM`);
  - **casos 3 e 4:** as COR0005 respondidas traziam um terceiro CAR, e a operação seguiu com o informado. Provavelmente
    foram recusadas.
- **Prova 0.5.3:**
  - captura o CAR da operação hoje (`PRT_BEM`) no passo 11;
  - o caso tira o CAR atual de lá, e não mais da última mensagem;
  - toda alteração cujo CAR não ficou na operação vira aviso;
  - o relatório lista as colunas de `MSG`, para achar onde fica o retorno do Bacen.

Para rodar, na máquina do banco: copiar `referencias/gabarito.csv`, que não vai ao Git, e executar
`python diagnostico/prova_gleba.py`. O relatório fica em `saidas/prova_gleba.txt`.

- **Você:** roda as capturas na máquina do banco e traz o relatório. **Claude:** escreve as consultas e corrige.
- O relatório volta **sem nome, CPF nem número completo**. O dado do cliente fica na máquina do banco.
- **Pronto quando:** os quatro casos de referência batem, ou se sabe qual campo será manual.

## Etapa 1: parecer individual

O portal nasce rodando na máquina do analista, só em `localhost` e sem login. Assim a etapa não espera
certificado nem servidor.

| Bloco | O que se faz |
|---|---|
| 1.1 Contrato e envio | Esquema do caso, com valor, fonte e data de cada campo. Botão no ANALISA que gera o arquivo |
| 1.2 Motor do modelo | Lê `analise.yaml`: itens, campos, versões, regras e travas |
| 1.3 Telas | Análise individual e parecer, com edição no lugar, colagem de imagem e gravação automática |
| 1.4 Mapas | Figuras na contratação e hoje, área, percentual com denominador e distância. **Prancha A4** com legenda, escala, norte, texto e marcações do analista. Camadas: CAR vizinhos (estilo CAR Polygon), embargos, autos de infração e outras bases, a combinar conforme o projeto evolui |
| 1.5 Word e PDF | Documento pelo modelo, sem o nome do analista nem nas propriedades do arquivo |
| 1.6 Caso real | Um analista faz um parecer do começo ao fim, e se mede o tempo |
| 1.7 Ajustes do primeiro uso | Número único, operação COP/XER e dependência no topo; cards; filtros; RCO; distâncias no mapa; prancha deitada no Word; textos dos domínios da desclassificação |
| 1.8 Captura no portal | O analista digita o número único (e, se houver, o CAR novo) no portal, que roda a captura no SAS desta máquina e abre o caso, sem baixar nem anexar arquivo |
| 1.9 Resumo da operação | No topo da Análise individual, um quadro da operação, como o do projeto Audit: informações gerais, itens financiados, imóvel e glebas utilizadas, cada campo com a origem |
| 1.10 Edição do mapa | Mapa de fundo (satélite e ruas) com zoom de detalhe, grade UTM, pontos com coordenadas, setas, círculos e retângulos, centróide e aparência de cada camada, para o analista e o validador entenderem a área |

**Andamento**

- **1.1 feito, 21/12/2026 (ANALISA 1.3.0).** O contrato está em `contrato/caso.py`, versão 1.0, com esquema em
  `contrato/caso.schema.json`. O caso tem:
  - campos com valor, fonte, situação (capturado, calculado, manual, não veio, corrigido) e data da captura;
  - mensagens do RCO, glebas com `Medida` (área dentro e total, nunca só o percentual) e CARs com as versões;
  - avisos.
  Correção exige motivo e o original. Campo que não veio e campo manual vazio viram pendência.
  `nucleo/envio.py` monta o caso a partir da prova, e a tela **Executar modelo** baixa o JSON.
  - **Mudança de stack:** o contrato usa só a biblioteca padrão, com dataclasses, e não Pydantic. A máquina do banco
    não tem Pydantic, e ele exige pacote compilado. A conferência e o esquema saem das anotações de tipo. O portal
    usa as mesmas classes.
  - **Falta no caso:** a geometria da gleba e do CAR (`geometria_wkt` existe, mas a prova não captura o WKT; entra
    com a captura definitiva, junto com os mapas do bloco 1.4) e o CAR novo, que é manual até o portal consultar o
    SICAR.
  - **Captura definitiva:** a prova serve de captura por ora. Ao fazer `modelos/reversao_gleba_fora_car`, só muda o
    mapa `FONTES` em `envio.py`.

- **1.2 feito, 21/12/2026.** O modelo está em `analises/reversao_gleba_fora_car/analise.yaml`, versão 1.0, e o motor em
  `portal/motor.py`.
  - **O modelo:** oito seções, quatro entendimentos, os campos do caso que o parecer exige, os 28 itens do checklist de
    exemplo (a revisar com a área) e os nove textos das telas, cada um com quem escreve.
  - **O que o motor faz:**
    - confere o modelo e lista todos os problemas de uma vez;
    - aplica as versões, com `de`, `ate` e alterações por versão, e mostra a diferença entre duas versões;
    - sugere a situação dos itens objetivos a partir do caso, sem marcar nada;
    - monta o texto de partida com os dados do caso. Um dado que faltou vira `[falta: …]` e trava o envio;
    - aplica as travas do envio, inclusive dado obrigatório do caso e "favorável com pendência";
    - tira o título do entendimento;
    - monta o parecer por seção, e o item pendente vai para "Pendências e diligências".
  - Três itens ficam como "falta a consulta", porque a captura ainda não traz o dado: dados contratuais, deslocamento
    entre versões do CAR e mapas. Os dois últimos chegam no bloco 1.4.

- **1.3 feito, 21/12/2026.** O portal abre com `portal.bat` (ou `python -m portal`) em `http://127.0.0.1:8601`, no
  navegador da máquina.
  - **Mudança de stack:** servidor da biblioteca padrão (`http.server`), e não FastAPI, pelo mesmo motivo do contrato:
    a máquina do banco não tem o pacote. Uvicorn e FastAPI voltam a ser avaliados na etapa 2, no servidor da intranet.
  - **Segurança local:** atende só em 127.0.0.1, confere o cabeçalho `Host`, exige cabeçalho próprio nas gravações e
    usa política de conteúdo que só aceita script do próprio portal.
  - **Telas, no visual de `telas.html`:**
    - **Minhas análises:** abre o `caso_<número>.json` gerado no ANALISA.
    - **Análise individual:**
      - checklist por grupo, com a sugestão do sistema e o botão Aceitar, a situação e a explicação;
      - painel do caso com dados e origem, correção com motivo, mensagens do RCO, glebas e CAR, imagens (colar,
        arrastar ou escolher), avisos e histórico.
    - **Parecer:**
      - folha com o logotipo;
      - cada trecho com quem escreve e se está pronto, com edição no lugar e volta ao texto de partida;
      - as travas do envio ao lado.
  - **Gravação:** cada alteração grava na hora, em `portal_dados/` (fora do Git, porque tem dado de cliente):
    - a análise;
    - um histórico só de acréscimo, com o usuário do Windows;
    - as imagens pelo hash.
  - Word, PDF e o envio para validação aparecem desativados. Chegam nos blocos 1.5 e na etapa 2.

- **Prova 0.5.3 rodada, 21/12/2026 (oitava execução).**
  - **O estado 5 é erro.** A tabela `DB2RCO.TIP_EST_MSG` tem 12 estados, e não os 5 do dicionário do RCO. O 4 é
    "Respondida" e o 5 é "Respondida com informação de erro". Os casos 3 e 4 ficam explicados: as duas COR0005 com o
    terceiro CAR voltaram com erro, e a operação seguiu com o CAR informado. No caso 6, a COR0005 de 22/06/2026, com
    estado 4, foi a que trocou o CAR. A COR0001 de 18/08/2026, com estado 5, voltou com erro.
  - O caso usa a tabela. A reserva no código passou a ser a mesma lista, e o aviso diz "o Bacen respondeu com erro,
    e a alteração não entrou".
  - Duas pontas soltas: a contagem da `PRT_BEM_RLCD_MSG` ainda saiu com "?" (o relatório passa a ler pela ordem das
    colunas) e a situação do CAR saiu "Cancelad". A 0.6.0 lê o tamanho da coluna `TX_EST_CAR` no Oracle para saber se
    o corte é da base.

- **1.4 feito, 21/12/2026 (ANALISA 1.4.0).** Mapas e prancha A4 no portal.
  - **Captura (prova 0.6.0, etapa 12).** O Oracle traz o WKT das glebas e só das versões do CAR que o parecer
    desenha: a vigente em cada data de emissão e a mais recente de cada CAR. São fatias de 4.000 caracteres, uma por
    linha, juntadas no Python e conferidas pelo tamanho total. Uma geometria que chega incompleta fica fora do mapa,
    com aviso. A etapa também procura no catálogo do RCO colunas com cara de geometria: a gleba em WKT das COR0001 e
    COR0005 pode estar guardada por mensagem.
  - **Contrato 1.1.** A versão do CAR ganha `id` e `geometria_wkt`. Quem lê a 1.0 continua lendo.
  - **CAR novo.** Em "Caso para o parecer", o CAR novo da defesa pode ser apontado entre os CARs da captura. Entra
    como dado do analista, com as versões, a geometria e a área da gleba dentro dele.
  - **Geometria sem shapely** (`nucleo/geo.py`). A máquina do banco não tem shapely nem pyproj. A área e o
    percentual continuam vindo do Oracle. O portal mede só o que o Oracle não mede: a distância da gleba a cada CAR e
    o deslocamento do CAR entre a contratação e hoje. As duas medidas usam um plano local no elipsoide GRS80 e
    aparecem como "aproximação plana no portal".
  - **Tela Mapas**, com três figuras (na contratação, hoje e CAR novo), cada uma com camadas, medidas com a origem e
    "o que faltou". A prancha A4 deitada tem:
    - título, logotipo, legenda, norte, escala gráfica e numérica;
    - as medidas, a observação do analista e as marcações (ponto e texto, que se arrastam);
    - o rodapé com as fontes.
  - **Saídas da prancha.** Ela pode ser impressa ou ir ao parecer como figura PNG de 200 dpi, já com legenda. Tudo
    grava na hora, na própria análise.
  - **Camadas a combinar:** CAR vizinhos, embargos e autos de infração. Aparecem na tela como "a combinar", porque
    dependem de captura ainda não definida.
  - **Sem imagem de satélite.** O portal não busca mapa de fundo na internet. Isso fica para quando houver uma
    fonte de imagem aprovada.

- **Prova 0.6.0 rodada, 22/12/2026 (nona execução). Levou uns 20 minutos.**
  - **A geometria chegou inteira.** Vieram 45 geometrias (10 glebas e 35 versões de CAR), todas completas, todas em
    SRID 4674 e todas cabendo numa fatia só. As distâncias batem com o Oracle: onde ele diz 0% hoje, o portal mede
    a gleba fora do CAR. Casos 1 e 2: 1,64 km, com o CAR deslocado 3,56 km. Caso 3: 413 m e 460 m. Caso 5: 1,27 km.
    No caso 6 o CAR de hoje ainda cobre a gleba.
  - **As versões do CAR são semanais e têm intervalos.** Cada versão vale uma semana (por exemplo, de 02/06 a
    08/06/2025). A data da contratação do caso 4 (01/08/2025) cai num intervalo sem versão. O caso e o mapa passam a
    usar a anterior mais próxima, com aviso.
  - **"Cancelad" é corte da base.** A coluna `TX_EST_CAR` é VARCHAR2 de 8 caracteres. O caso completa o valor para
    "Cancelado" e diz na observação que ele veio cortado.
  - **O RCO não guarda a geometria.** Nenhuma coluna do RCO tem WKT, coordenada ou LOB: as 15 achadas eram de crédito
    (o "CRD" do nome). A geometria continua vindo do Oracle.
  - **Tempo.** A prova não media o tempo de cada etapa. O peso estava em três lugares:
    - as consultas de diagnóstico da etapa 11, que varriam tabelas de 15 a 30 milhões de linhas, uma delas com
      `upper()`, que impede o índice;
    - as interseções de todas as versões do CAR (5.980 na etapa 6 e 2.433 na etapa 9);
    - a leitura do "CAR gravado na base".
  - **Prova 0.6.1.**
    - Saem as buscas já respondidas.
    - A etapa 5 escolhe uma vez as versões que o parecer usa: a de cada data de emissão (ou a anterior mais
      próxima) e a mais recente. As etapas 6, 9 e 12 só cruzam essas.
    - A leitura do "CAR gravado na base" fica opcional (`--car-na-base`); sem ela, o relatório usa a `PRT_BEM` da
      etapa 11.
    - O relatório mostra o tempo de cada etapa, de cada leitura e o total.

- **1.5 feito, 22/12/2026 (ANALISA 1.5.0).** Word e PDF do parecer, pelos botões da tela Parecer.
  - **Word sem pacote novo.** O .docx é escrito direto em XML (`portal/documento.py`). Traz:
    - o cabeçalho com o logotipo, "Banco do Brasil" e a classificação `#interna`, como nos pareceres da área;
    - o título pelo entendimento, os dados da operação e as seções na ordem do modelo;
    - as medidas, os trechos do checklist e as figuras com legenda numerada;
    - o rodapé "Minuta, ainda sem validação da Diretoria", com a página.
    A página é A4 retrato, com as margens dos pareceres da área. O que falta (`[falta: ...]`, texto a preencher,
    figura sem legenda) sai marcado em amarelo.
  - **Sem o nome de quem gerou.** As propriedades do arquivo saem sem autor e sem "modificado por". O arquivo pede ao
    Word que tire os dados pessoais ao salvar, então o analista que editar e salvar também não deixa o nome. O
    histórico do portal continua registrando quem gerou: ele fica na máquina e não vai no arquivo.
  - **PDF do mesmo .docx.** A conversão usa o LibreOffice, se houver, ou então o Word da máquina pelo PowerShell,
    sem arquivo de script, para não esbarrar na política de execução. O Word exporta sem as propriedades: o PDF sai
    sem autor. Se a conversão travar (prazo de 3 min) ou falhar, o portal fecha só o Word que ele abriu. O do analista
    fica aberto. Sem Word nem LibreOffice, a tela abre a impressão da folha em A4 retrato, para "Salvar como PDF".
  - **Uma folha só.** Os dados do alto e a frase das medidas passaram para o servidor (`estado().folha`). A tela e o
    Word usam os mesmos.
  - **Conferido aqui.** O Word abriu o arquivo e gerou o PDF. Nem o .docx nem o PDF trazem o usuário do Windows ou o
    do Office.
  - **A conferir na máquina do banco:** se o Word abre pelo PowerShell (alguma política pode bloquear o COM) e quanto
    tempo leva.
  - **Falta da área:** o Word padrão (`parecer.docx`). Quando vier, o cabeçalho, o rodapé e os estilos dele substituem
    os de agora, e o conteúdo continua vindo do portal.

- **Prova 0.6.1 rodada, 22/12/2026 (décima execução). Levou 28 min 42 s.**
  - **O tempo estava quase todo numa etapa.** Somadas, as etapas 1 a 11 levaram menos de 3 minutos. A etapa 12
    (geometrias) levou 25 min 52 s.
  - **A causa.** O gerador das fatias (`connect by level <= 250`) entrava como o lado de fora da junção. O Oracle
    estima uma linha para ele, então refazia a leitura das geometrias para cada uma das 250 fatias possíveis. Dá 250
    leituras de uns 6 s, o mesmo tempo das etapas 6 e 9, que leem as mesmas versões uma vez só.
  - **O resto confirmou a 0.6.0.**
    - 70 geometrias (10 glebas e 60 versões de CAR), todas inteiras e numa fatia só.
    - As mesmas distâncias.
    - O caso 4 já desenha a versão anterior mais próxima, com aviso.
    - Os 12 estados da `TIP_EST_MSG`.
  - **Caso 7, novo.** Não tem CAR no gabarito. A prova não desenha o CAR dele, que só a captura de verdade traz.
  - **Prova 0.6.2.**
    - A etapa 12 faz duas consultas: uma mede quantas fatias a maior geometria precisa, e a outra gera só essas.
      Com uma fatia são duas leituras, em vez de 250.
    - O espaço vai como "_" e volta no Python, porque o SAS apaga o espaço no fim de cada fatia.
    - A parte do CAR na consulta ganhou nomes de coluna próprios. Sem gleba na lista, a consulta quebraria.

- **1.6 preparado, 22/12/2026 (ANALISA 1.6.0).** O que falta é o caso real em si, na máquina do banco, pelo roteiro
  [CASO_REAL.md](CASO_REAL.md).
  - **Captura sem digitar o CAR (prova 0.6.3).** O caso 7 da 0.6.1 mostrou que, sem o CAR no gabarito, a prova não
    trazia CAR nenhum. A etapa das mensagens do RCO passou para antes da etapa 5. A etapa 5 junta três fontes:
    - o CAR digitado;
    - o da operação hoje (`PRT_BEM.NR_CAR`);
    - o de cada mensagem (`PRT_BEM_RLCD_MSG.NR_CAR`).
    Cada código é posto no formato do Oracle e conferido antes de ir à consulta.
  - **Tempo de trabalho.** A tela manda um sinal a cada 30 s, só com a aba visível, em foco e usada nos últimos 2
    minutos. Cada sinal conta 30 s para a tela de onde veio (análise, mapas, parecer). Duas abas não contam em dobro.
    O relógio sai do histórico: do caso aberto ao primeiro Word e ao primeiro PDF. Fica em `medicao.json`, ao lado
    da análise.
  - **Painel Caso real**, na tela Parecer. Mostra o tempo e guarda a estimativa do jeito de hoje e as anotações do
    analista.
  - **Relatório em QR.** Gerado no portal, pela mesma rotina do QR da prova. Leva:
    - o tempo, o entendimento e as contagens: checklist, sugestões aceitas e mudadas, campos por situação (com os
      ids), textos e figuras;
    - as travas, as vezes que o Word e o PDF saíram, as falhas do PDF, os avisos e as anotações.
    Não leva texto do parecer nem o nome de quem trabalhou. Número longo e CAR saem só com o final.
  - **O que o caso real vai responder:** o tempo contra o de hoje, quanto das sugestões o analista aceita, que campos
    ele corrige, se o PDF sai pelo Word do banco e o que ele ainda muda à mão no Word.

- **1.7 feito, 22/12/2026 (ANALISA 1.7.0).** Sugestões do analista depois de abrir o portal sem caso:
  - **Nomes.** Número único é o número único; **operação** é o número do COP (basta ele) ou do XER (precisa do prefixo
    da agência). O topo da análise mostra dependência (prefixo e nome), número único, operação e referência Bacen,
    com botão de copiar para levar ao Sisbb. A lista, a folha do parecer e a prancha também.
  - **Captura (prova 0.6.4).** A operação e o sistema vêm da etapa 1 (`TCOP183_TXT.NRO_OPER`, `SG_SIS_OGM`) ou da
    `OPR_NO_BC`. O prefixo, ainda não: a etapa 13 nova lê o catálogo do DB2 (colunas da `CDL_RRL`, `OPR_NO_BC`,
    `DSCL_OPR`, `CTR_OPR`, `TCOP100` e tabelas com nome e prefixo de dependência), traz a cédula e a operação no
    Bacen inteiras e, se achar a tabela de dependências, o nome. O caso usa a primeira coluna `CD_PRF...` que vier,
    com a coluna dita na fonte. O QR mostra o que foi achado, sem dado de cliente.
  - **Desclassificação com texto.** Motivo (MTV_DSCL, domínio Bacen), tipo (TIP_DSCL) e situação (EST_DSCL) saem como
    "999 – Outros", com a origem ao lado. As tabelas são "Somente Lógico" no dicionário, então a lista mora em
    `nucleo/dominios.py`. O estado segue EST_DSCL, e não TIP_EST_DSCL: nas provas, toda operação a reverter veio com 4,
    "acatada"; em TIP_EST_DSCL o 4 seria "revertida parcialmente". A 0.6.4 lista a `DSCL_OPR` inteira para confirmar.
  - **Análise individual.** Os seis painéis da direita viraram cards, todos à vista, com um resumo e um selo; o
    escolhido abre embaixo. O checklist tem filtros com contagem: Todos, Falta avaliar ou explicar, Não avaliado,
    Conforme, Não conforme, Pendente e Não se aplica. Na tabela do RCO, o foco é a mensagem, a data e hora, o CAR e a
    gleba; tipo e estado vão menores, à direita.
  - **Mapas.** A prancha ocupa a largura da tela, com os controles embaixo. Linhas tracejadas ligam os pontos mais
    próximos entre a gleba e cada CAR e entre dois CARs, com a distância escrita; uma seta liga os centros do CAR da
    contratação e do de hoje ou do novo. O CAR da contratação entra de fundo nas figuras de hoje e do CAR novo. Tudo
    se esconde pela camada "Distâncias no mapa". Na aba do CAR novo, "(não informado)" troca o "(sem CAR)", e o aviso
    diz onde informar.
  - **Word.** A prancha (imagem deitada) vai numa página A4 deitada só dela, com cabeçalho e rodapé próprios; o resto
    continua em retrato. Conferido no Word desta máquina: 3 páginas, a do meio deitada.

- **Prova 0.6.4 rodada, 22/12/2026 (décima primeira execução).** **5 min 07 s** no total, contra 28 min 42 s da 0.6.1:
  a etapa 12 (geometria) caiu de 25 min 52 s para 11 s, com as 78 geometrias completas.
  - A etapa 13 nova levou 1 min 50 s: a busca por nome de coluna no catálogo inteiro varre o SYSCOLUMNS. Ela achou:
    - na `CDL_RRL`, o sistema condutor (`SG_SIS_CDU_CDL`) e dois prefixos, o original (`CD_PRF_OGNL_CDU`) e o atual
      (`CD_PRF_ATU_CDU`);
    - na `CTR_OPR`, `CD_PRF_DEPE_CDU`, `CD_PRF_DEPE_NEGR` e `CD_PRF_DEPE_EXEC`;
    - na `DSCL_OPR`, `NR_OPR` e `NR_PRPT`, que a etapa 7 não trazia. A `DSCL_OPR` tem uma só coluna de estado, então
      vale o domínio EST_DSCL;
    - os nomes em `DB2MST.TAB_DEPE_CFMD_BCRO` (`NM_DEPE`) e `DB2MST.PTAT` (`NM_RDZ_PTAT`).
  - Três falhas: o nome da dependência não veio, porque o catálogo guardou só a coluna do nome dessas tabelas, e não
    a do prefixo; a operação não veio nos casos 1, 2 e 7, sem linha no TCOP183 e com `OPR_NO_BC` vazia; e o
    `SG_SIS_OGM` do TCOP183 é o sistema de origem da proposta (veio "PNG"), não COP ou XER.
  - No caso 1, o exemplo do analista (2209 – Correntina), o prefixo atual veio 2009. Falta ver se o original é 2209,
    isto é, se a operação mudou de agência.
- **Prova 0.6.5, 22/12/2026 (ANALISA 1.7.1).** A etapa 13 lê o catálogo só pelo nome das tabelas (índice) e busca o
  nome nas duas tabelas do MST. A etapa 7 traz `NR_OPR`. O caso usa a operação da desclassificação, o sistema
  condutor da cédula e o prefixo atual; se o original for outro, ele aparece como "na contratação". O QR lista,
  por caso, todos os prefixos da cédula e do contrato e os nomes achados.

- **Prova 0.6.5 rodada, 22/12/2026 (décima segunda execução).** **3 min 20 s** no total; a etapa 13 caiu para 4 s.
  - Operação certa nos 7 casos: COP nos casos 1, 2 e 7, pela `DSCL_OPR.NR_OPR` (o caso 1 termina em 9257, como o
    analista conferiu no Sisbb); XER com a agência nos casos 3 a 6, pelo TCOP183. O sistema condutor da cédula
    separa os dois.
  - Prefixo: o original e o atual são iguais nos 7 casos e batem com o do contrato. O caso 1 é 2009, Correntina,
    como o analista confirmou.
  - O nome da dependência não veio: a chave da captura não tem acesso a `DB2MST.TAB_DEPE_CFMD_BCRO` (SQL0551N). A
    `PTAT` é de pontos de atendimento e não tem as agências. Falta uma fonte com acesso; até lá, o analista informa
    o nome em Dados da operação.

- **1.8 feito, 22/12/2026 (ANALISA 1.8.0): a captura dentro do portal.** Em Minhas análises, o painel **Nova análise
  pela captura** recebe o número único, o CAR novo da defesa (opcional), a chave e a senha do SAS:
  - o portal abre a sessão, atribui as libraries (as do Oracle com a senha salva em Configurações), roda a prova
    0.6.5 passo a passo, monta o caso e abre a análise. O arquivo do caso continua aceito, como caminho alternativo;
  - a tela mostra o tempo de cada etapa enquanto roda, e o detalhe de cada falha;
  - como na prova, uma etapa que falha não para as outras: a da identificação (sem acesso à tabela de dependências)
    vira pendência, e o caso abre assim mesmo;
  - a senha do SAS só passa da requisição para a abertura da sessão: não fica no portal, no estado da tela, nem em
    disco. Uma captura por vez;
  - o CAR novo que chega depois entra por **Capturar de novo**, na Análise individual: a nova captura traz as versões
    e a geometria e abre uma análise nova do mesmo número único. Preencher o CAR novo na análise que já existe fica
    para quando o caso puder ser atualizado sem perder o que o analista já escreveu.

- **Captura Audit 2.0.0, 23/12/2026 (ANALISA 1.8.1).** O `.egp` atualizado do colega foi convertido no modelo
  `audit_captura`. O SQL original, com o tempo de cada tarefa, está em `modelos/audit_captura/original/`. O `.egp` levou
  2 h 29 min para 24 operações, quase tudo em cinco junções que traziam tabelas inteiras do DB2. O modelo agora as lê
  só nas chaves da lista, por SQL direto. A etapa 7 nova traz a gleba e o WKT do Oracle (GerarGlebas). Falta rodar no
  banco e comparar as contagens. Na mesma versão, o CAR das mensagens do RCO ganhou uma linha própria no portal.

- **Provas 0.6.6 e 0.6.7 (ANALISA 1.8.2 e 1.8.3), rodadas: o nome da dependência.** O dicionário de dados mostra cópias da tabela de
  dependências em schemas que a chave já lê: `DB2COP.TB_DEPENDENCIA` e `DB2MCO.TB_DEPENDENCIA___B` (as duas "Base
  MST"), `DB2MCI.DEPENDENCIA` e `DB2RCO.DEPE`. A etapa 13 tenta as quatro, com as colunas do prefixo e do nome
  escolhidas pelo catálogo, e o relatório lista as colunas delas para acertar a escolha se errar. As do `DB2MST`
  ficam só no catálogo. A 0.6.7 (ANALISA 1.8.3) põe na frente `DB2MCI.TAB_DEPENDENCIA`, que o analista achou, só com
  o nome vigente (`DTA_ENCERRAMENTO` em 31/12/9999).
  Resultado: as quatro cópias não estão no catálogo; `DB2MCI.TAB_DEPENDENCIA` (`COD_PREF_DEPE`, `NOM_DEPENDENCIA`)
  deu o nome certo nos 7 casos, em 3 min 05 s. Cada prefixo tem duas linhas vigentes, o nome e o `SAA-<nome>` (posto
  de atendimento eletrônico): o SAA só vale se não houver outro nome (ANALISA 1.8.4). A 0.6.8 (ANALISA 1.8.5) traz também a UF
  (`END_SIGL_UF`): "2009 – Correntina – BA". É a fonte do nome no bloco 1.9.

- **Captura Audit 2.0.0 rodada no banco (23/12/2026):** 16 operações, 7 etapas em 38,3 s, contra 2 h 29 min do
  Enterprise Guide; 19 utilizações, todas encontradas no Oracle. A lista das 24 de referência se perdeu
  (`RESULTS.NR_UNCO_OPR` foi sobrescrita). A tela Executar modelo ganhou o Relatório para QR (ANALISA 1.8.6).

- **Prova 0.6.9 (ANALISA 1.8.7), a rodar: busca pela proposta e pela operação.** Na fase de proposta não há número
  único (demandas como os alertas de desmatamento do MapBiomas chegam antes da formalização). A etapa 14 lê o
  catálogo de `DB2COP.TCOP183` e `TCOP100`, procura os 7 casos pela proposta (`TCOP183_TXT.NRO_PROP` ou
  `DSCL_OPR.NR_PRPT`), pela operação (`DSCL_OPR.NR_OPR` ou `TCOP183_TXT.NRO_OPER`) e pelo número único, e conta as
  propostas sem número único na `RESULTS.TCOP183_TXT`. Daí sai a busca da "Nova análise pela captura".

  **Resultado (23/12/2026, 18 min 55 s, a etapa 14 em 58 s):**
  - **proposta:** `DB2COP.TCOP183.NRO_PROP` achou os 7 casos, uma linha cada. A linha traz `NRO_OPER` (a operação,
    COP ou XER), `SGL_SIST_RSPV_CNDU` (COP ou XER), `PRF_DEPE` (a agência), `COD_SITU_PROP` (5 nos 7, todos
    formalizados), `DTA_PROP` e `NRO_UNIC_OPR`, que vem preenchido nos XER e vazio nos COP;
  - **operação COP:** `DB2COP.TCOP100.NRO_OPER` achou os 3 casos COP, e a linha traz `NRO_PROP` e o número único em
    `NRO_OPER_BASE_OPR`. Pela proposta, a `TCOP100` dá a mesma linha;
  - **operação XER:** o número do XER na `TCOP100` cai em outras operações (numeração diferente). O caminho é a
    `TCOP183` por `NRO_OPER` com `PRF_DEPE` e `SGL_SIST_RSPV_CNDU = 'XER'`, ou a `DB2COP.TCOP406P`
    (`PRF_DEPE`, `NRO_OPER_XER`); ainda não testados direto;
  - **número único:** `TCOP183.NRO_UNIC_OPR` nos XER e `TCOP100.NRO_OPER_BASE_OPR` nos COP;
  - **`RESULTS.TCOP183_TXT`:** 77,7 milhões de linhas, 41,7 milhões sem número único, com proposta de hoje: a cópia
    traz a fase de proposta, mas lê-la inteira leva quase 1 min. A busca vai direto à `DB2COP.TCOP183`, pelo índice;
  - falta o domínio de `COD_SITU_PROP`, para saber quando a proposta ainda não foi formalizada;
  - **feito no ANALISA 1.8.9:** a "Nova análise pela captura" busca por número único, proposta, operação COP ou
    operação XER com a agência. O XER vai primeiro pela `VRC_OPR_ITEM_PPTO` (agência e operação dão a proposta) e,
    sem item proposto, pela `TCOP183` com `NRO_OPER`, `PRF_DEPE` e sistema XER; os dois a confirmar na primeira
    rodada. Proposta sem número único para a captura com o motivo;
  - a etapa das mensagens do RCO levou 14 min nesta rodada (foi de 14 a 28 s nas anteriores), e as outras também
    ficaram mais lentas: parece carga do DB2 na hora. Acompanhar na próxima rodada.

- **1.9 a fazer: o resumo da operação.** Inspirado na tela de resultado do projeto Audit de um colega, que situa o
  analista na operação. Um quadro no topo da Análise individual, com a origem de cada campo, como o resto do caso:
  - **informações gerais:** operação, data de formalização, situação da proposta, estado de condução e a data dele,
    município e UF, ano safra, finalidade, linha de crédito, tipo e nome da assistência técnica;
  - **itens financiados:** proposta, destinação, produto, descrição, valor, área e quantidade, e o total;
  - **imóvel:** nome, município e UF, área total, código do bem, CAR, e se é próprio ou arrendado (pelo dono do bem
    contra o cliente);
  - **glebas utilizadas:** gleba, utilização e área, com o total.

  A captura do portal passa a trazer essas tabelas (`TCOP117`, `TCOP142`, `IMOVEL_RURAL`, `BEM`, `CTR_OPR`, os domínios
  do MCO e a assistência técnica), do jeito rápido do `audit_captura` 2.0.0: só as chaves da operação, por SQL direto.
  O contrato do caso ganha a seção da operação, e o Word pode levar o quadro aos dados do parecer. O nome da
  dependência, com a UF, vem de `DB2MCI.TAB_DEPENDENCIA` (provas 0.6.7 e 0.6.8).

- **1.10 a fazer: a edição do mapa.** Pedido de 23/12/2026, para chegar perto do que o CAR Polygon permite ajustar
  dentro do mapa e facilitar o entendimento do analista e do validador:
  - **grade UTM** nos eixos x e y, com as marcas em metros;
  - **pontos** com rótulo editável (Ponto A, Ponto B…) e a coordenada escrita automaticamente; o analista escolhe,
    ponto a ponto, se mostra latitude e longitude ou UTM;
  - **setas, círculos e retângulos**, cada um com cor, opacidade e espessura ajustáveis;
  - **centróide** de cada geometria (gleba, CAR), com a coordenada;
  - **aparência das camadas:** cor da linha e do preenchimento, opacidade, espessura, ligar e desligar;
  - **mapas de fundo**, também com ajuste de aparência (opacidade, brilho, contraste).

  **Análise do mapa de fundo (23/12/2026).** O analista acha o do CAR Polygon básico e o do InfoGeo melhor no zoom
  máximo. O InfoGeo (`C:\INFOGEO\InfoGEO_v2`) usa o Leaflet 1.9.4 com o Leaflet.draw, carregados de CDN, e dois
  fundos: OpenStreetMap (ruas) e Esri World Imagery (satélite), ambos com `maxZoom: 19`. O zoom bom vem da imagem da
  Esri no nível 19, uns 30 cm por pixel, e não de um ajuste especial. A proposta para o portal:
  - **Leaflet** (licença BSD-2), copiado para `portal/estatico/`, sem CDN: a máquina do banco atualiza pelo pendrive
    e a política de segurança do portal (CSP) não carrega script de fora;
  - **os mesmos fundos do InfoGeo**, que já roda no banco: Esri World Imagery e OpenStreetMap, com a atribuição na
    tela e na prancha. Zoom até o nível 21, esticando o 19 (`maxNativeZoom`), para marcar ponto com precisão. Sem
    fundo, ou se ele não carregar, o mapa segue como hoje;
  - **ferramentas de desenho próprias**, em vez do Leaflet.draw, parado desde 2018: ponto, seta, círculo e
    retângulo. As marcações ficam na análise como GeoJSON, com o estilo, e voltam na prancha A4 e no Word;
  - **coordenadas em SIRGAS 2000** (SRID 4674, o das geometrias capturadas): latitude e longitude em graus decimais
    ou em graus, minutos e segundos; UTM com zona, hemisfério, E e N, calculados pelo próprio ponto com as fórmulas
    da Transversa de Mercator, sem `pyproj`, que a máquina do banco não tem;
  - **a prancha A4** leva o fundo como imagem, a grade UTM e as marcações. Para isso as imagens precisam vir com
    CORS, que a Esri e o OpenStreetMap dão.

  **A confirmar no banco antes de começar:**
  - se o navegador da máquina do analista alcança `server.arcgisonline.com` e `tile.openstreetmap.org` (o InfoGeo
    indica que sim);
  - os termos de uso: os dois exigem atribuição; o OpenStreetMap proíbe uso intenso e download em massa, e a Esri
    pede conta para uso em aplicações. Se o uso do InfoGeo já tem aval da área, o mesmo vale aqui;
  - a privacidade: ao pedir as imagens, o navegador informa ao servidor de fora a região que está olhando (não o
    cliente, o CAR nem a operação). O InfoGeo já faz isso; confirmar que é aceito. O portal só pede fundo quando o
    analista liga;
  - se o BB tem servidor de mapas interno (o do CAR Polygon, por exemplo), que seria preferível a um de fora.

- **Você:** Word padrão, textos-base e checklist provisório. O modelo tem versões, então o checklist pode mudar depois.
- **Pronto quando:** um analista conclui um caso real sem ajuda.
- **Decisão, 21/12/2026: o visual é o das telas aprovadas** (`telas.html`, análise individual e parecer). Um spike
  em Streamlit com três layouts foi comparado e preterido. Entram na tela: as mensagens do RCO em ordem (inclusão e
  alterações, com o CAR e a gleba de cada uma) e o mapa com a prancha A4 e as camadas do bloco 1.4.

## Etapa 2: portal e validação

| Bloco | O que se faz |
|---|---|
| 2.1 Instalação | Pacote offline, dois serviços, Nginx com HTTPS, backup diário **com teste de restauração** |
| 2.2 Login e perfis | Cinco perfis, bloqueio de tentativas, recuperação do administrador pelo servidor. Menu de consultas SQL, só para o administrador e a equipe Geo |
| 2.3 Validação | Fila, versões, comentário, devolução, reedição com lista de → para, manifestação |
| 2.4 Repositório | Busca, pareceres restritos, conferência de PDF, histórico encadeado |
| 2.5 Piloto | Uma Gerag e quem valida na Dirag, com poucos casos |

- O acesso é conferido **no servidor, em cada consulta**, e não só escondido na tela. É o ponto mais testado da etapa.
- **Você:** entra pelo Cofre Digital com segundo fator e roda a instalação. O Claude não alcança o servidor.
- **Pronto quando:** a Diretoria valida, devolve e reedita casos reais, e um parecer restrito não aparece para outra Gerag.

## Etapa 3: lote

| Bloco | O que se faz |
|---|---|
| 3.1 Requisição | Número, prazo e planilha de operações |
| 3.2 Captura em lista | Uma execução no SAS para todas as operações |
| 3.3 Fila do SICAR | Um por vez, com pausa, cache por CAR e retomada |
| 3.4 Triagem | Grupos por situação geográfica e operações que dividem o CAR |
| 3.5 Rascunhos e saída | Texto-base por grupo, revisão um a um, pacote por operação e planilha-resumo |

- **Captura noturna**, quando todo o SAS estiver pronto: as consultas rodam de madrugada, por modelo ou do projeto
  todo, logo depois do retorno do Bacen. De manhã o analista já encontra os casos capturados.
- **Pronto quando:** uma requisição real sai completa. O primeiro lote deve ser pequeno, por causa do firewall do SICAR.

## Etapa 4: novos modelos

| Bloco | O que se faz |
|---|---|
| 4.1 Editor | Incluir, aposentar, prévia, publicar com motivo. O motor já existe desde a etapa 1 |
| 4.2 Segundo modelo | NDVI, com figuras vindas do BBDATACUBE. Prova que o motor não ficou preso ao CAR |

- **Pronto quando:** a área publica uma versão nova sem alterar código.

## Como conduzir as conversas

- **Uma conversa por bloco ou par de blocos**, começando por este arquivo. Nas duas medidas, cada passo releu cerca de 190
  mil tokens de histórico. Conversas mais curtas reduzem essa parte.
- Cada bloco termina com testes, commit e uma linha aqui dizendo o que foi feito.
- Ao fim da etapa 1, refazer a estimativa com o que ela gastou de verdade.

## O que pode mudar a conta

| Se acontecer | Efeito |
|---|---|
| A ligação operação → gleba não existir no SAS | A gleba entra por arquivo. A etapa 3 perde parte do ganho |
| O CAR da contratação não vier do Oracle | O demonstrativo é anexado à mão. O parecer individual continua viável |
| O servidor alcançar o SAS | A captura pode ir para o portal. Trabalho a mais, depois da etapa 3 |
| Não houver LibreOffice | O PDF sai da máquina do analista |
| A Diretoria exigir assinatura no documento | Integração nova, não estimada |
| Login institucional | Só a entrada muda |
