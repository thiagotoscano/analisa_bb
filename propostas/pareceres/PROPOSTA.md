# ANALISA Pareceres: proposta

Escrita em 17/12/2026. Nada aqui foi implementado. As telas estão em
[telas.html](telas.html), que abre direto no navegador, com dados fictícios.

O checklist em HTML anexado na conversa é **só referência** de estrutura, de JSON e de consultas.
Ele não tem ligação com o sistema, e os itens definitivos ainda serão escolhidos com a área.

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
  parecer.docx      Word padrão com logo e marcadores {{campo}}, editado pela área no Word
  textos.yaml       textos-base por situação e normas citáveis, com vigência e link
  referencias/      pareceres de exemplo, só para consulta
```

Regras:

- Todo campo guarda valor, fonte, captura e versão, data e hora. Corrigir exige motivo e preserva o original.
- O sistema **sugere** a situação dos itens objetivos. Só uma pessoa confirma.
- Dado que não veio vira pendência visível, nunca campo em branco silencioso.
- Parecer iniciado na versão 1.0 do modelo termina na 1.0.

## De onde vem cada campo

| Campo | Candidato | Situação |
|---|---|---|
| Operação | `NR_UNCO_OPR` char(17), `NRO_UNIC_OPR` ou `NRO_OPER` | A confirmar. O número do exemplo tem 9 dígitos |
| Contrato, proposta | `NRO_OPER`, `NRO_PROP` | A confirmar |
| Referência Bacen | `NR_REF_RCR` | A confirmar |
| Cliente, MCI | `NM_CLI`, `CD_CLI` | A confirmar |
| Produto, valor | `NOM_LNCR`/`NOM_PROD`, soma de `VLR_ITEM_FINC` | A confirmar |
| Formalização | `DTA_PARA_FORM` | A confirmar se é a data efetiva ou a prevista |
| CAR informado | `CD_REG_CAR`, do cadastro do imóvel | **Atenção:** pode ser o CAR de hoje, não o da contratação. Procurar também em `DB2RCO` |
| Gleba | `NR_UTZO_GER`, via `DB2COP.LCZC_GEO_EPRD_OBJ` | **A ligação não casou** na última execução de referência (`modelos/audit_captura/README.md`) |
| CAR na contratação | `ORASIG.CAR_ORG_EXNO`, versão vigente na data | Captura `consulta_car` existe, um CAR por vez e ainda não comparada |
| Desclassificação | `OPR_RRL_DSCF`, `MTR_OPR_RRL_DSCF`, `DSCL_OPR`, `DSCL_ITEM_FNCD` | Só no dicionário. Testar acesso e colunas |
| Matrícula | Documento anexado | Manual |
| Área, percentual, distância | `analise.py` e `geo.py` do CAR Polygon Extractor | Código pronto para área e sobreposição; falta a distância entre versões |

O ganho maior está na linha “CAR na contratação”: o Oracle guarda as versões do CAR com início e fim de
vigência. Dá para dizer onde o CAR estava no dia do contrato sem depender de imagem salva.

## Lote

1. Entrada por lista, planilha ou direto da fila de desclassificadas, por motivo e período.
2. Uma captura para a lista inteira. O SQL já junta contra uma tabela de parâmetros.
3. Triagem por situação geográfica: CAR deslocado depois, fora desde a contratação, outro CAR cobre a gleba,
   cobertura parcial, dado faltando.
4. Rascunhos por grupo, com o mesmo texto-base. O analista revisa um a um.
5. Saída: um parecer e um pacote por operação, mais a planilha-resumo do lote.

Cuidados: o firewall do SICAR já alertou uma vez, e no servidor todas as consultas saem do mesmo IP. Usar fila
única, ritmo controlado e cache por código de CAR. Aprovação em massa pela Diretoria fica fora até ela pedir.

## Entrega

- **Word** editável, com logo. Se for alterado fora do portal, volta como nova versão.
- **PDF** com código de verificação.
- **Página no portal**, com mapa e evidências, para a Diretoria ler e decidir.
- **Pacote de evidências** (ZIP): dados, geometrias, imagens, documentos, consultas usadas e hash de cada arquivo.
- **Planilha do lote**.
- **Aviso por e-mail** só com o link, sem dado de cliente.

Situações: rascunho, conferência, validação, devolvido, validado, aguarda Banco Central, registrado no Sicor-web.
Versão enviada não muda mais. A trilha com hash pode partir do `historico.py` do BBDATACUBE.

## Ordem de construção

| Etapa | Entrega | Pronto quando |
|---|---|---|
| 0. Prova com um caso real | Captura de um parecer já concluído | Os campos batem com o parecer, a gleba aparece e a distância calculada é próxima da registrada nele |
| 1. Parecer individual | Um modelo, do número ao Word | Um analista conclui um caso real pelo sistema |
| 2. Portal e validação | Login, fila, versões, repositório | A Diretoria valida um parecer e a trilha mostra quem e quando |
| 3. Lote | Triagem e geração por grupo | Um lote real sai com um pacote por operação |
| 4. Novos modelos | Editor e segundo modelo (NDVI) | A área publica um modelo sem alterar código |

A etapa 0 vem antes de qualquer tela. Se a ligação entre operação e gleba não casar, o resto muda.

## Riscos

- **Identidade.** Os aplicativos da área usam senha única compartilhada ou cadastro próprio. Validação da Diretoria
  precisa de login individual, de preferência a chave corporativa.
- **Sigilo bancário e LGPD.** O repositório terá nome de cliente e operação. Precisa de perfis, registro de quem
  abriu o quê, backup e prazo de guarda definidos com a área responsável.
- **PDF no servidor.** Ele não tem Word. Verificar LibreOffice nos repositórios internos. Sem isso, o PDF sai da máquina do analista.
- **Código repetido.** SICAR, INCRA e SAS já existem em duplicidade no BBDATACUBE. O portal seria a terceira cópia.
  Separar um pacote comum antes da etapa 2.

## Decisões em aberto

1. Que login o geoeinovacao.intranet.bb.com.br usa hoje?
2. Quem valida: um nível (Diretoria) ou dois (colega confere, Diretoria valida)?
3. Qual o volume mensal e o tamanho típico de um lote?
4. O servidor aceita um serviço novo, com banco de dados e pasta para arquivos?
5. Qual parecer concluído serve de prova na etapa 0?
