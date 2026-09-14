# Servidor da Plataforma de Serviços Geo e Inovação

Onde vão morar os arquivos de infraestrutura do servidor da área — o
`Dockerfile`, o `compose` e o que mais for preciso para implantar o
ANALISA e os outros sistemas.

## O que já se sabe

O acesso é pelo **Cofre Digital (Password Safe)**, o gerenciador de
usuários privilegiados do banco. Está documentado no PDF desta pasta.
O que ele determina, na prática:

**Entra-se como `root`, por SSH, sem ter a senha.** O cofre atua como
proxy e injeta a credencial; nenhuma senha trafega nem fica com quem
acessa. Instalar Docker, portanto, é possível — a permissão existe.

```
ssh ldap.bb.com.br\<chave>@root@<servidor>@cofredigital.servicos.bb.com.br
```

(barra simples partindo do Windows, dupla do Linux ou Mac)

**Não há SSH direto até o servidor.** Tudo passa pelo proxy, com 2FA do
BB Funci a cada sessão. Duas consequências:

- Cópia de arquivo é por WinSCP ou FileZilla apontando para o cofre, com
  o usuário no formato `ldap.bb.com.br\<chave>@root@<servidor>`. É por aí
  que uma imagem Docker exportada com `docker save` chega ao servidor.
- **Implantação automatizada está fora de alcance.** Cada sessão exige
  aprovação e segundo fator de uma pessoa; não há como um pipeline
  entrar sozinho. O processo será sempre alguém conectando e rodando.

**Sessão não aprovada em 5 minutos cai.** A sessão interativa é um meio
de administrar, não um lugar para deixar coisa rodando: o app precisa
subir como serviço — `restart: unless-stopped` no compose, ou unit do
systemd — e não dentro de um terminal SSH aberto.

## O que ainda não se sabe

Três perguntas decidem o formato da imagem, e nenhuma está respondida
pelo guia de acesso:

1. O servidor alcança `sasanlapp8.intranet.bb.com.br:8591`, o Oracle
   `exa02-scan.servicos.bb.com.br:1521` e os DB2? Sem isso o app sobe e
   não conecta.
2. Existe registry interno de imagens, ou a imagem vai por
   `docker save` / `docker load`?
3. Os JARs do IOM podem ir para dentro da imagem, do ponto de vista de
   licença? Se não, há duas saídas: montá-los como volume, a partir da
   instalação que já existe, ou conectar por STDIO sobre SSH, que
   dispensa Java e JARs — se o servidor SAS for Linux e aceitar SSH.
