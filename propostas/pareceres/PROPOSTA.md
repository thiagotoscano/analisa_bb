# ANALISA Pareceres: proposta

Escrita em 17/12/2026 e revista no mesmo dia, com as respostas do Thiago e a leitura dos sete pareceres de
referência. Nada aqui foi implementado. As telas estão em [telas.html](telas.html), que abre direto no navegador,
com dados fictícios.

O checklist em HTML anexado na conversa é **só referência** de estrutura, de JSON e de consultas.
Ele não tem ligação com o sistema, e os itens definitivos ainda serão escolhidos com a área.

## O que já está decidido

| Tema | Resposta | Consequência no desenho |
|---|---|---|
| Login | O site não tem login institucional. Será criado um próprio, só para o portal | Um usuário por pessoa, com perfil. Ver “Acesso” |
| Fluxo | Análise por Gerag ou Dirag. Validação pela Dirag, geralmente em um nível | Sem etapa de conferência por padrão. Um segundo nível fica como opção do modelo |
| Reedição pela Diretoria | Acontece na prática: a Diretoria aproveita a análise inicial, reedita e valida sem devolver | Pode mudar tudo, inclusive o entendimento, sem segundo validador. Basta o registro: versão do analista, o que mudou e o motivo |
| Nome no parecer | Só o de quem validou | Quem analisou é consultado no portal, no repositório e no histórico |
| Consulta entre Gerags | Uma Gerag enxerga os pareceres das outras. Alguns precisam ser ocultados, por auditoria, demanda extraordinária e outros motivos | Acesso aberto por padrão, inclusive ao que a Diretoria mudou. Quem valida na Dirag ou o administrador restringe. Ver “Pareceres restritos” |
| Administração | Um administrador no início, o responsável pelo projeto. A equipe Geo e Inovação num segundo momento | O mesmo perfil cuida de usuários e publica as versões do modelo |
| Pareceres já emitidos | Os favoráveis de requisição do Banco Central não precisam receber a ressalva de autorização | A ressalva fixa vale só para os pareceres novos |
| Itens do modelo | A área inclui e aposenta itens quando a demanda muda | Modelo com versões. Ver “Manutenção do modelo” |
| Volume | Lotes variados, demanda crescente em 2027, vinda do Banco Central, sem estimativa | A unidade de trabalho é a **requisição**, com prazo. Fila no servidor em vez de tamanho fixo |
| Servidor | Aceita serviço novo, banco de dados e pasta de arquivos | Portal separado do ANALISA, como proposto |
| Referências | Pasta `referencias/`, com sete pareceres | Definem as seções do parecer e servem de gabarito na etapa 0 |
| Visual | Aprovado. Seguir o das telas | Cores e componentes de `telas.html` valem para o portal |
| Origem dos dados | Mostrar de onde veio cada campo foi bem recebido | Fica em todas as telas, inclusive para quem valida |

A pasta `referencias/` tem nome, CPF, MCI e número de operação de clientes, e os documentos são #interna.
**Não vai para o Git.**

## O formato

Duas partes, com uma fronteira clara:

| Parte | Onde roda | O que faz |
|---|---|---|
| **ANALISA** (o de hoje) | Máquina do analista | Abre a sessão SAS e Oracle, captura os dados e envia o pacote do caso |
| **Portal de Pareceres** (novo) | Servidor da intranet | Consulta SICAR e INCRA, análise, imagens, Word e PDF, validação, repositório |

Por que separar:

- A senha do SAS é pessoal. O ANALISA atende só `localhost` justamente para não expô-la.
- Não se sabe se o servidor alcança o SAS (8591) e o Oracle (1521). A pergunta está aberta em
  `infra/servidor_geo/README.md`. SICAR e INCRA responderam de lá em 18/09/2026.
- A Diretoria precisa só de navegador. Não instala Python, Java nem ANALISA.
- Colar imagem, comentar e salvar sozinho são simples numa página web e trabalhosos no Streamlit.

Se um dia o servidor alcançar o SAS, o botão de captura muda de lugar e o resto continua igual.

**Alternativa mais simples:** tudo no ANALISA e só o PDF publicado no site. Fica pronta antes, mas a
Diretoria recebe arquivos soltos, sem fila, comentário ou registro de quem validou.

## O que a norma exige do desenho

A IN BCB nº 758, de 08/07/2026, alterou as regras do Sicor. Segundo o resumo publicado:

- a reversão é feita no Sicor-web pelo **diretor responsável pela área de crédito rural**;
- ele registra, **para cada operação**, a documentação que comprova a justificativa;
- desclassificação originada em supervisão do Banco Central só é revertida com autorização expressa dele;
- a documentação fica à disposição do Banco Central pelo prazo legal;
- há prazo para alterar o CAR e a localização da gleba no Sicor, conforme o caso.

Consequências:

1. O pacote de evidências é por operação, mesmo quando a análise é em lote.
2. “Validado pela Diretoria” não encerra o caso. Faltam a autorização, quando exigida, e o registro no Sicor-web.
3. “A desclassificação veio de supervisão?” é campo obrigatório.

> Só foram lidos resumos, não o texto oficial. Conferir no Banco Central antes de escrever regra ou texto de modelo.
> Fonte: <https://atlaspublico.com.br/noticias/banco-central-detalha-prazos-de-alteracao-de-registros-no-69994>

## O que é um modelo de análise

Hoje “modelo”, no ANALISA, é uma **captura** (`modelos/<id>/modelo.yaml` e os `.sas`). O modelo de análise é
uma camada acima: usa uma ou mais capturas e termina num documento.

```
analises/reversao_gleba_fora_car/
  analise.yaml      campos e fontes, itens do checklist, regras, figuras, etapas de aprovação
                    cada item e campo traz a versão em que entrou e, se for o caso, a que o retirou
  parecer.docx      Word padrão com logo e marcadores {{campo}}, editado pela área no Word
  textos.yaml       textos-base por situação e normas citáveis, com vigência e link
  referencias/      pareceres de exemplo, só para consulta
```

Regras:

- Todo campo guarda valor, fonte, captura e versão, data e hora. Corrigir exige motivo e preserva o original.
- O sistema **sugere** a situação dos itens objetivos. Só uma pessoa confirma.
- Dado que não veio vira pendência visível, nunca campo em branco silencioso.
- Parecer iniciado na versão 1.0 do modelo termina na 1.0.

## Manutenção do modelo

A área cuida da lista no Editor de modelo, sem mexer em código.

| Ação | O que acontece |
|---|---|
| **Incluir item** | Informa o que verificar, a orientação, o grupo e como é preenchido. Fica no rascunho |
| **Aposentar item** | Some das análises novas. Continua nos pareceres antigos, que precisam mostrar o que foi verificado na época |
| **Incluir de novo** | O item volta a partir da próxima versão |
| **Alterar campo de texto** | Muda quem preenche e se é obrigatório, também pelo rascunho |
| **Publicar versão** | Pede o motivo. Guarda quem mudou, quando, por quê e a lista do que mudou |

- Nada é apagado. Só o que entrou no rascunho e ainda não foi publicado pode ser removido.
- A versão nova vale para as análises iniciadas depois dela. Dá para ver a prévia sem afetar o caso em andamento.
- **Item respondido pelo analista:** a área inclui sozinha.
- **Item automático:** se o dado já vem na captura, basta apontar o campo. Se vem de tabela nova, alguém ajusta antes a
  consulta no ANALISA. Até lá, o analista responde, e o item fica marcado como “falta a consulta”.
- **Item novo ou modelo novo?** Se a pergunta da análise é a mesma, mudam os itens. Se a pergunta muda, duplica-se o
  modelo. O caso do rebanho, por exemplo, não usa mapa nem CAR.

## Onde cada pessoa escreve

Cada lugar tem uma tela no protótipo. Roxo é campo do analista, verde é da Diretoria.

| Lugar | Quem | O que escreve | Vai para o parecer? |
|---|---|---|---|
| Checklist (Análise individual) | Analista | Explicação do item. Obrigatória se ele ficar pendente ou não conforme | Sim, na seção indicada. Item pendente cai em “Pendências e diligências” |
| Folha do parecer | Analista | Motivo, leitura das figuras, fundamentação, conclusão | Sim, no próprio lugar |
| Dados da operação | Analista | Correção de um dado capturado, com motivo | Sim. O valor original fica guardado |
| Validação | Diretoria | Manifestação | Sim, na última seção |
| Parecer e checklist, abertos pela validação | Diretoria | Reedição de qualquer parte | Sim. A versão do analista fica guardada |
| Validação | Diretoria | Motivo da reedição | Não. Fica no histórico |
| Validação | Diretoria | Comentário sobre um trecho | Não. Aparece ao lado do trecho quando o parecer volta |

Quem define os campos é a área, no Editor de modelo: nome, orientação, quem preenche, seção, se é obrigatório e se
começa vazio ou com texto de partida. Cada trecho do parecer é de um destes tipos:

- **Dado capturado:** vem do SAS, do Oracle ou do SICAR.
- **Analista escreve:** campo livre. Se começar com texto de partida, precisa ser editado ou marcado como correto.
- **Texto do modelo, adaptável:** redação da área. Se alguém adaptar, quem valida vê o aviso.
- **Texto do modelo, fixo:** só a área muda, no modelo. Exemplo: a ressalva de competência.
- **Diretoria escreve:** preenchido na validação.

### Reedição pela Diretoria

Na prática, a Diretoria às vezes aproveita a análise inicial do analista (o Assessor de Agronegócios), reedita e valida
sem devolver. O portal permite isso. O controle deixa de ser o bloqueio e passa a ser o registro.

Quem valida tem três caminhos:

| Caminho | Quando usar | O que o portal exige |
|---|---|---|
| Validar | Está de acordo | Manifestação |
| Reeditar e validar | A análise serve de base, mas algo precisa mudar | Manifestação e, se mudou mais que o texto, o **motivo da reedição** |
| Devolver | Falta trabalho do analista | Comentário no trecho |

- Dá para reeditar tudo: textos, entendimento, dados capturados, situação e explicação dos itens, imagens.
- Não há um modo a escolher. O portal compara com o que o analista enviou e mostra a lista do que mudou, de → para.
- Se o entendimento muda, a conclusão recebe o texto de partida do novo entendimento. Ela e o motivo precisam ser revisados.
  A frase padrão da manifestação também muda: não faria sentido dizer “de acordo com o entendimento proposto”.
- As travas do envio valem também aqui. Não se valida como favorável com item pendente, por exemplo.
- Nasce uma nova versão. A do analista não muda e continua consultável.
- O analista é **avisado** do que mudou, sem precisar agir. Serve de retorno para as próximas análises.
- O parecer traz só quem validou: “Validado por …, Dirag, em …”. Antes disso, o rodapé diz “Minuta, ainda sem validação da
  Diretoria”. Quem analisou, a lista de mudanças e o motivo ficam no portal.
- O nome do analista também não pode escapar pelas propriedades do Word e do PDF (campo “Autor”) nem pelo pacote de
  evidências, que costumam acompanhar o documento.
- O repositório marca os pareceres reeditados. Com isso se vê onde o modelo ou a orientação precisam melhorar.

**Decidido:** basta o registro, mesmo quando o entendimento muda. Como a mesma pessoa pode mudar a conclusão e validar, o
histórico é o que sustenta a decisão. Por isso ele só recebe acréscimos: ninguém edita nem apaga, nem o administrador.

## O que os pareceres de referência mostram

São sete: quatro favoráveis e três desfavoráveis. Cinco tratam de gleba que ficou fora do CAR depois de o CAR mudar,
um de CAR cancelado e um de rebanho não encontrado na fiscalização. Por isso o primeiro modelo é “gleba fora do CAR”.

**Estrutura comum**, adotada nas telas: motivos, identificação, regularidade ambiental e fundiária, adequação ao
Manual de Crédito Rural, conclusão e análise geográfica. As seções do Manual quase não mudam entre os favoráveis
(texto do modelo). Motivo, regularidade e conclusão é que mudam (texto do analista).

**Falhas que o sistema evita:**

| Encontrado | Como o modelo trata |
|---|---|
| Um parecer desfavorável com título “favorável” | Título sai do entendimento escolhido |
| Dois com “a gleba nº” e o número em branco | Campo obrigatório vazio impede o envio |
| Um mapa com o número de outra operação, do mesmo cliente | Figura gerada a partir do caso |
| Três dizem que o CAR foi cancelado, mas o próprio documento o mostra ativo ou pendente | Texto de partida por situação, com revisão obrigatória |
| Nenhum traz data de emissão, nem registro de quem analisou | O login registra quem analisou, no portal. O parecer sai com quem validou e a data |

**Ressalva de autorização:** os dois desfavoráveis de gleba fora do CAR citam a IN BCB 758 e a autorização do Banco
Central. Três favoráveis também nasceram de requisição do Banco Central e não mencionam essa autorização. A ressalva
fixa do modelo resolve isso daqui para a frente. A área decidiu que os já emitidos ficam como estão.

**Operações que dividem o CAR:** quatro dos sete pareceres formam dois pares com o mesmo cliente e o mesmo CAR. Na
triagem, o sistema junta esses casos para aproveitar o mapa e a leitura, sem misturar dados nem documentos.

**Evidências que se repetem:** demonstrativo do SICAR do CAR antigo e do novo, mapa na contratação e depois, mapa com
o CAR novo, parcelas do SIGEF ou matrículas. Os dois demonstrativos e os mapas podem ser gerados pelo portal.

A pasta traz também um roteiro de análise em Markdown. Dele vêm três regras que o modelo deve seguir: todo percentual
informa o denominador, não há percentual mínimo que aprove sozinho e ausência de registro não prova irregularidade.

## De onde vem cada campo

| Campo | Candidato | Situação |
|---|---|---|
| Número único | `NR_UNCO_OPR` char(17) | Os sete pareceres usam o número de 17 dígitos, a chave que a captura já aceita. O de 9 dígitos é o contrato |
| Contrato, proposta | `NRO_OPER`, `NRO_PROP` | A confirmar |
| Referência Bacen | `NR_REF_RCR` | A confirmar |
| Cliente, MCI | `NM_CLI`, `CD_CLI` | A confirmar |
| Produto, valor | `NOM_LNCR`/`NOM_PROD`, soma de `VLR_ITEM_FINC` | A confirmar |
| Formalização | `DTA_PARA_FORM` | A confirmar se é a data efetiva ou a prevista |
| CAR informado | `CD_REG_CAR`, do cadastro do imóvel | **Atenção:** pode ser o CAR de hoje, não o da contratação. Procurar também em `DB2RCO` |
| Gleba utilizada e gleba informada | `NR_UTZO_GER`, via `DB2COP.LCZC_GEO_EPRD_OBJ` | **A ligação não casou** na última execução de referência (`modelos/audit_captura/README.md`) |
| CAR na contratação | `ORASIG.CAR_ORG_EXNO`, versão vigente na data | Captura `consulta_car` existe, um CAR por vez e ainda não comparada |
| Desclassificação | `OPR_RRL_DSCF`, `MTR_OPR_RRL_DSCF`, `DSCL_OPR`, `DSCL_ITEM_FNCD` | Só no dicionário. Testar acesso e colunas |
| Serviço técnico: número, estado, apontamentos, observação, encerramento | GST (`RLZC_SRVC_TCN`, `FCH_SRVC_TCN`) | Falta mapear. A library `DB2GST` abriu no teste de vocês. Os textos dos apontamentos ocupam boa parte do parecer de rebanho |
| Sistema e dependência de condução, modalidade, vencimento, estado | Tabelas de contrato | Falta mapear. Estão em cinco dos sete pareceres |
| CAR novo, apresentado na defesa | Documento, conferido no SICAR | Manual, com consulta automática |
| Matrícula | Documento anexado | Manual |
| Área, percentual, distância | `analise.py` e `geo.py` do CAR Polygon Extractor | Código pronto para área e sobreposição; falta a distância entre versões |

O ganho maior está na linha “CAR na contratação”: o Oracle guarda as versões do CAR com início e fim de
vigência. Dá para dizer onde o CAR estava no dia do contrato sem depender de imagem salva.

## Lote

1. Entrada pela requisição do Banco Central: número, data, prazo e lista de operações. Planilha e fila de
   desclassificadas continuam como alternativa.
2. Uma captura para a lista inteira. O SQL já junta contra uma tabela de parâmetros.
3. Triagem por situação geográfica: CAR deslocado depois, fora desde a contratação, outro CAR cobre a gleba,
   cobertura parcial, dado faltando. Operações com o mesmo CAR aparecem ligadas.
4. Rascunhos por grupo, com o mesmo texto-base. O analista revisa um a um.
5. Saída: um parecer e um pacote por operação, mais a planilha-resumo do lote.

Cuidados: o firewall do SICAR já alertou uma vez, e no servidor todas as consultas saem do mesmo IP. Usar fila
única, ritmo controlado e cache por código de CAR. Aprovação em massa pela Diretoria fica fora até ela pedir.

Sem estimativa de volume, o portal registra desde o primeiro lote quantas operações entraram, o tempo até a
validação e quantas voltaram. Com isso se dimensiona 2027. Espaço em disco não preocupa: os sete arquivos somam
10 MB, perto de 1,5 MB por parecer. O pacote de evidências vai ocupar mais e precisa ser medido.

## Acesso

Login próprio do portal, com a chave como usuário e senha diferente da senha do banco.

| Perfil | Escreve | Valida | Consulta |
|---|---|---|---|
| Analista Gerag | As próprias análises | Não | Todas as Gerags, menos os restritos |
| Analista Dirag | As próprias análises | Não | Todos, menos os de pessoas indicadas |
| Validador Dirag | Manifestação, comentários e reedição | Os de outras pessoas | Todos, menos os de pessoas indicadas. Restringe e libera |
| Consulta | Não | Não | Só os validados, menos os restritos |
| Administrador | Não | Não | Só a lista, sem abrir o parecer. Cuida de usuários, perfis e modelos. Restringe e libera |

- Como a Dirag analisa e valida, **quem fez a análise inicial não a valida**, mesmo tendo os dois perfis. Reeditar a
  análise de outra pessoa e validar é permitido, com registro.
- O portal começa com **um administrador**, o responsável pelo projeto. A equipe Geo e Inovação entra num segundo momento.
  Enquanto houver só um, prever como recuperar o acesso pelo servidor, para uma senha perdida não parar o portal.
- Uma pessoa pode ter mais de um perfil. Criar usuário e mudar perfil também entram no histórico.
- O administrador cria o usuário, e a pessoa define a senha no primeiro acesso. Senha guardada só como hash, com
  bloqueio após tentativas erradas.
- O portal registra quem abriu, escreveu, validou e baixou cada parecer.
- **Precisa de HTTPS.** A configuração atual do Nginx para o app do CAR usa só a porta 80, e nela a senha trafega
  aberta. Pedir certificado interno antes de criar usuários.
- O `auth_db.py` do InfoGEO serve de ponto de partida (hash e sessões). Faltam perfis, bloqueio de tentativas e trilha.
- Se vier o login institucional, só a entrada muda. O histórico já está ligado à chave.

### Consultas SQL

Menu visível só para o administrador e a equipe Geo e Inovação. Serve para conferir e testar as consultas.

- Mostra o SQL de cada captura, com a versão, a descrição e as fontes. É o próprio arquivo que o sistema executa, e não
  uma cópia.
- **Testar** roda a consulta com poucas operações e mostra linhas, tempo e erro. O teste não altera parecer nenhum e
  fica no histórico, com quem rodou.
- O menu não edita o SQL. Mudança entra como versão nova, com teste, porque pareceres já emitidos dependem da anterior.
- Nenhuma senha aparece.
- O portal só testa se o servidor alcançar o SAS e o Oracle, o que falta confirmar. Até lá, o teste é feito no ANALISA,
  que já mostra o SQL em **Conecta Banco de Dados → SQL e modelos**. O ANALISA não tem login próprio: lá a aba aparece
  para todos que o usam.

### Pareceres restritos

O parecer nasce aberto a todas as Gerags a partir do envio para validação. Quando houver motivo, o Validador da Dirag ou
o administrador o restringe:

| Quem continua vendo | Exemplo de uso |
|---|---|
| A Dirag e a Gerag que analisou | Demanda extraordinária que interessa só a quem trabalha nela |
| Só a Dirag | Auditoria sobre a operação ou sobre a própria análise |
| Só pessoas indicadas | Caso reservado também dentro da Dirag |

- Vale para um parecer ou para a requisição inteira. Na requisição inteira, os pareceres que vierem depois já nascem restritos.
- Pede motivo (auditoria, demanda extraordinária, outro), explicação e data para rever. Nada é liberado sozinho: na data, o
  portal avisa quem restringiu.
- Quem não pode ver **não percebe que existe**: o parecer some da busca, das contagens, da planilha do lote e de Minhas
  análises, e o link direto responde “não encontrado”.
  Por isso o código do parecer não pode ser sequencial: um número pulado denunciaria o que foi ocultado.
- Se a análise ainda está em andamento na Gerag, o caso precisa passar a alguém da Dirag antes de ficar só com ela.
- Se outra pessoa abrir uma análise da mesma operação, o aviso de repetição vai para a Dirag, não para quem abriu.
- O que já foi baixado não volta. O portal mostra quem baixou antes da restrição.
- Restringir e liberar ficam no histórico, com nome, data e motivo.
- O administrador vê a lista para poder restringir e liberar, inclusive os já restritos, mas não abre o parecer nem baixa
  arquivos. Para ler, a pessoa precisa ter também outro perfil.
- Nos pareceres abertos, todas as Gerags veem quem analisou, o que a Diretoria mudou e o motivo da reedição.

## Entrega

- **Word** editável, com logo. Se for alterado fora do portal, volta como nova versão.
- **PDF** com código de verificação.
- **Página no portal**, com mapa e evidências, para a Diretoria ler e decidir.
- **Pacote de evidências** (ZIP): dados, geometrias, imagens, documentos, consultas usadas e hash de cada arquivo.
- **Planilha do lote**.
- **Aviso por e-mail** só com o link, sem dado de cliente.

O Word do modelo deve partir do padrão dos pareceres de referência: faixa com #interna, logo e fonte do banco.

Situações: rascunho, validação, devolvido, validado, aguarda Banco Central, registrado no Sicor-web.
Versão enviada não muda mais. A trilha com hash pode partir do `historico.py` do BBDATACUBE.

## Ordem de construção

| Etapa | Entrega | Pronto quando |
|---|---|---|
| 0. Prova com casos reais | Captura das operações de quatro pareceres de referência | Os campos batem com cada parecer, a gleba aparece e a sobreposição calculada é próxima da registrada |
| 1. Parecer individual | Um modelo, do número ao Word | Um analista conclui um caso real pelo sistema |
| 2. Portal e validação | Login, fila, versões, repositório | A Diretoria valida um parecer e a trilha mostra quem e quando |
| 3. Lote | Triagem e geração por grupo | Um lote real sai com um pacote por operação |
| 4. Novos modelos | Editor e segundo modelo (NDVI) | A área publica um modelo sem alterar código |

A etapa 0 vem antes de qualquer tela. Se a ligação entre operação e gleba não casar, o resto muda.

O passo a passo de cada etapa, a stack, os pedidos ao banco e a estimativa de tempo e tokens estão em [PLANO.md](PLANO.md).

Casos indicados para ela, todos em `referencias/`:

- **Os dois desfavoráveis de gleba fora do CAR.** Trazem os números da gleba utilizada e da informada. São o gabarito
  da ligação operação → gleba, hoje o maior risco.
- **Os dois favoráveis com 98,81% e o com 100% de sobreposição.** Para conferir a área do CAR antigo dentro do novo.
  Um dos que têm 98,81% basta, porque o par usa o mesmo CAR.

## Riscos

- **Login próprio.** Identifica a pessoa, mas depende de manter o cadastro em dia: quem muda de área precisa perder o
  acesso. Confirmar se a Diretoria aceita esse registro como validação ou se também quer assinatura no documento.
- **Sigilo bancário e LGPD.** O repositório terá nome de cliente e operação. Precisa de perfis, registro de quem
  abriu o quê, backup e prazo de guarda definidos com a área responsável. Como uma Gerag vê os pareceres das outras,
  mais pessoas acessam dados de cliente: confirmar também esse ponto. A restrição vale no portal. Quem administra o
  servidor ainda alcança os arquivos.
- **PDF no servidor.** Ele não tem Word. Verificar LibreOffice nos repositórios internos. Sem isso, o PDF sai da máquina do analista.
- **Código repetido.** SICAR, INCRA e SAS já existem em duplicidade no BBDATACUBE. O portal seria a terceira cópia.
  Separar um pacote comum antes da etapa 2.

## Decisões em aberto

1. **Para discutir depois.** A manifestação da Diretoria é obrigatória ao validar, ou basta nome e data? Opções: sempre
   obrigatória (como nas telas), obrigatória só quando houve reedição, ou opcional.
2. **Ainda não concluída.** Quais itens ficam no checklist definitivo do primeiro modelo? Não impede a etapa 0, que só
   confere dados. O modelo tem versões, então os itens podem mudar depois.
