# Instalar a plataforma ANALISA em outra máquina

Vale para o laptop de um colega ou para uma segunda máquina sua. São dois
caminhos, e o primeiro passo é descobrir qual deles é o seu.

## Qual caminho seguir

Na máquina de destino, com a rede do banco ativa:

```bat
git ls-remote https://github.com/thiagotoscano/analisa_bb.git
```

- **Respondeu** com uma linha de hash → siga o **Caminho A**.
- **Erro `403`, `unable to access` ou tempo esgotado** → o proxy do banco
  barra o GitHub. Siga o **Caminho B**.

Não dá para adivinhar pela máquina: já apareceram os dois casos aqui, em
laptops do mesmo time.

## Pré-requisitos, nos dois caminhos

- **Git** para Windows.
- **Python 3.11 ou 3.12**, 64 bits.
- **Java 8**, se for conectar ao SAS. O `sas_config.py` procura sozinho em
  `C:\Program Files (x86)\Java\jre1.8*` e similares. Sem Java 8 ele cai
  para o que houver, mas os JARs do IOM são do cliente SAS 9.4 e costumam
  quebrar em Java 17+.
- **VPN do BB**, para qualquer coisa que fale com o SAS.

---

## Caminho A — a máquina alcança o GitHub

```bat
cd C:\
git clone https://github.com/thiagotoscano/analisa_bb.git ANALISA_BB
cd ANALISA_BB
atualizar.bat
```

O `atualizar.bat` cria o `.venv` e instala as dependências. Pule para
**Conferir**.

Se o bloqueio for só de proxy corporativo, e não do github.com em si,
configurar o proxy do Git pode transformar um caso B em caso A:

```bat
git config --global http.proxy http://usuario:senha@proxy:porta
```

---

## Caminho B — o GitHub está barrado

O repositório viaja num arquivo `.bundle`, que o Git trata como um
repositório remoto comum. Quem tem o projeto gera o pacote; o destino
clona dele.

**1. Na máquina que já tem o projeto**, rode `exportar.bat`. Ele grava
`export\analisa_bb.bundle` com o histórico inteiro e o verifica.

**2. Copie a pasta `export\` inteira** para o destino, por pendrive ou
pasta de rede. Digamos que ficou em `C:\export`. O que vai nela:

| Arquivo | O que é | Precisa? |
|---|---|---|
| `analisa_bb.bundle` | O repositório inteiro, com todo o histórico (~1,3 MB) | **Sim** |
| `INSTALAR.md` | Este arquivo | — |
| `rodas/` | As dependências como wheels (~91 MB) | Só se o PyPI também estiver bloqueado |
| `catalogo-analisa.html` | O canvas de design, abre no navegador (~2,5 MB) | Se quiser ver o layout |

Se o `pip` funciona no destino, o `.bundle` sozinho basta.

**3. Clone do bundle:**

```bat
cd C:\
git clone C:\export\analisa_bb.bundle ANALISA_BB
cd ANALISA_BB
```

**4. Ambiente e dependências.** Se o PyPI responde, `atualizar.bat` faz
tudo. Se não responde, use os wheels — o `--no-index` impede o pip de
tentar a internet:

```bat
python -m venv .venv
.venv\Scripts\python.exe -m pip install --no-index --find-links=C:\export\rodas -r requirements-dev.txt
```

Para a pasta `rodas/`, o destino precisa ser **Python 3.12, 64 bits**:
alguns wheels são compilados para `cp312` / `win_amd64` e não instalam em
outra combinação. Pelo PyPI normal, qualquer Python 3.11+ serve.

Nunca copie o `.venv` da outra máquina — ele grava o caminho absoluto do
interpretador e quebra em outro perfil de usuário. Já aconteceu aqui.

---

## Conferir

Os testes não precisam de rede nem de SAS:

```bat
.venv\Scripts\python.exe -m pytest testes -q
```

Todos devem passar. Um pode aparecer como pulado: é o que procura a planilha
`NR_UNCO_OPR.xlsx`, que não vai no pacote, e ele se desativa sozinho.

Com a VPN ligada:

```bat
.venv\Scripts\python.exe diagnostico\ambiente.py
```

Procure `DNS: OK` e `TCP: OK` para `sasanlapp8.intranet.bb.com.br:8591`, e
confira qual Java foi escolhido.

E então:

```bat
run_app.bat
```

---

## Manter atualizado

**Feche a plataforma antes** (a janela preta do `run_app.bat`, e não só a aba do
navegador), rode `atualizar.bat` e abra de novo.

Depois de instalada, a máquina atualiza sempre com `atualizar.bat`, que
faz o pull e acerta as dependências. O que muda entre os dois caminhos é
só o que o `origin` dela é:

- **Caminho A** — `origin` é a URL do GitHub. `atualizar.bat` basta.
- **Caminho B** — `origin` é o arquivo `C:\export\analisa_bb.bundle`.
  Antes de rodar `atualizar.bat`, **copie o bundle novo por cima do
  antigo**. Sem isso o Git lê o arquivo velho, atualiza para um estado
  velho e não acusa erro nenhum. É a armadilha mais fácil de cair aqui.

Confira para onde o `origin` aponta com `git remote -v`.

### Trazer alterações de volta

O caminho B funciona ao contrário. No laptop de destino:

```bat
git bundle create C:\volta.bundle --all
```

E na máquina de origem:

```bat
git remote add outro C:\volta.bundle
git fetch outro
git log outro/main --oneline
git merge outro/main
```

---

## O que NÃO vai no pacote, de propósito

**`PROJETOS_SAS/`** — a pasta com o projeto do Enterprise Guide. O arquivo
`audit_captura_dados.egp` contém **seis credenciais em texto** (SILO e
BDADOS em texto puro; DB2I1481, EXPORTA e DICRE em codificação `{SAS002}`,
que é reversível com `PROC PWENCODE`, não criptografia). Espalhar cópias
dessa pasta multiplica a exposição — e um colega novo é exatamente mais
uma cópia.

Nada do projeto depende dela: o SQL das queries já foi extraído para
`modelos/`, e o programa de libnames para `sas/libnames/`, ambos sem
senha.

**`.venv/`** — recriado na instalação.

**`catalogo/` e `saidas/`** — cache e resultados, regeneráveis.

## Senhas

A senha do SAS (Sisbb) é digitada a cada conexão e nunca é gravada. As das
conexões opcionais (DB2I1481, EXPORTA, SILO, Oracle SIGRO) são digitadas uma
vez em **Configurações** e ficam em `%LOCALAPPDATA%\ANALISA`, cifradas para o
seu usuário do Windows. Elas não vão no pacote, e o arquivo copiado para outra
máquina não abre: o colega usa as credenciais dele, não as suas.
