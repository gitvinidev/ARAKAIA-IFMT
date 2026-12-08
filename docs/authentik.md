# Contas, pedidos e Authentik

Como funcionam as aplicações `contas` e `pedidos` e como configurar o Authentik, que guarda as senhas. O que cada view faz está em `docs/contas-e-pedidos.md`.

## O que mudou

### Contas (login com Authentik)

As telas de **Entrar** e **Criar conta** continuam sendo as do site. A diferença é que as senhas agora ficam no [Authentik](https://goauthentik.io), e não no banco do Django.

- **Criar conta:** o Django cria o usuário no Authentik pela API (o nome de usuário é o e-mail), define a senha lá e guarda no site só o perfil (nome, telefone, organizador). A senha passa pelos validadores do Django (tamanho mínimo, senha comum, só números). Se algo falhar no meio, o usuário criado no Authentik é apagado.
- **Entrar:** o Django confere o e-mail e a senha executando o fluxo de login do Authentik pela API (*flow executor*). Se estiverem certos, abre a sessão no site. O carrinho do visitante continua o mesmo, porque o id dele fica guardado na sessão.
- **Cadastro:** depois de criar a conta, a pessoa vai para a tela de entrar, voltando depois para a página de origem.
- **Quero organizar eventos:** `contas/organizador/` ativa a área de organizador na conta que a pessoa já usa.
- **Recuperar senha:** o link "Esqueci minha senha" abre o fluxo de recuperação do Authentik, que envia um e-mail com o link para definir a nova senha.
- Contas que existem só no Authentik ganham um perfil no site no primeiro login.

### Pedidos

- **Compra atômica:** `confirmar_pagamento` roda numa transação e trava os lotes (`select_for_update`). Se algo falhar no meio, nada é gravado: nem pedido, nem baixa de estoque, nem ingressos. Antes de cobrar, confere de novo se o evento está publicado e não encerrado, se o lote está liberado e se o estoque basta. Se não, volta para o resumo do pedido com o motivo.
- **Meus ingressos:** separa próximos, já realizados (selo "Realizado", sem QR code) e cancelados, e lista os pedidos.
- **Cancelamento com reembolso (simulado):** o dono pode cancelar um pedido de evento que ainda não aconteceu. Os ingressos voltam ao estoque, o pedido fica marcado como cancelado e o reembolso como solicitado (pedido gratuito não gera reembolso). Os ingressos cancelados continuam em **Meus ingressos**, sem QR code.
- **Admin:** a lista de pedidos mostra cancelamento e reembolso, e tem a ação **Marcar reembolso como feito**.
- Nova migration: `pedidos/0002_pedido_cancelamento`.

## Configuração

### 1. Authentik e servidor de e-mail de teste

O Authentik roda separado do projeto, numa pasta própria, com o `compose.yml` oficial:

```bash
mkdir authentik && cd authentik
curl -O https://docs.goauthentik.io/compose.yml
python -c "import secrets; print('PG_PASS=' + secrets.token_urlsafe(36)); print('AUTHENTIK_SECRET_KEY=' + secrets.token_urlsafe(60))" > .env
```

No mesmo `.env`, acrescente o endereço do Authentik. A partir da versão 2026.11 ele não sobe sem essa variável (o erro no log é *No base URL is configured*):

```
AUTHENTIK_WEB__BASE_URL=http://localhost:9000
```

Na mesma pasta, crie o `compose.override.yml` com o [Mailpit](https://mailpit.axllent.org), que recebe os e-mails sem enviar nada de verdade:

```yaml
services:
  mailpit:
    image: axllent/mailpit
    restart: unless-stopped
    ports:
      - "8025:8025"

  server:
    environment: &email
      AUTHENTIK_EMAIL__HOST: mailpit
      AUTHENTIK_EMAIL__PORT: 1025
      AUTHENTIK_EMAIL__USE_TLS: "false"
      AUTHENTIK_EMAIL__USE_SSL: "false"
      AUTHENTIK_EMAIL__FROM: "Arakaia <nao-responda@arakaia.local>"

  worker:
    environment: *email
```

Suba tudo com `docker compose up -d` e crie o administrador em <http://localhost:9000/if/flow/initial-setup/> (com a barra no final). Os e-mails aparecem em <http://localhost:8025>.

Para desligar, use `docker compose stop`. **Não use `docker compose down -v`**, porque o `-v` apaga o banco do Authentik.

### 2. Painel do Authentik (<http://localhost:9000/if/admin/>)

1. **Conta de serviço:** em **Diretório → Usuários → Novo usuário → Conta de serviço**, crie `arakaia-api`.
2. **Permissões:** em **Diretório → Funções**, crie a função `arakaia-cadastro` com as permissões **globais** *Can add User*, *Can view User*, *Can change User*, *Can delete User* e *Reset password*. Sem *Can delete User*, um cadastro que falha no meio deixa o usuário sobrando no Authentik. Ligue a função a um grupo e coloque `arakaia-api` nesse grupo. A lista de membros esconde contas de serviço até você desligar **Hide service-accounts**.
3. **Token:** em **Diretório → Tokens e senhas de aplicativo → Criar**, com usuário `arakaia-api`, intenção **API Token** e **Expiring desmarcado**. Copie a chave (60 caracteres).
4. **Recuperação de senha:** em **Fluxos e estágios → Fluxos → Importar → Caminho local**, importe `example/flows-recovery-email-verification.yaml`. Depois, em **Sistema → Marcas → authentik-default**, escolha `default-recovery-flow` como **Fluxo de recuperação**.

Para conferir o token (deve responder `200`):

```bash
curl -s -o /dev/null -w "%{http_code}" -H "Authorization: Bearer SEU_TOKEN" "http://localhost:9000/api/v3/core/users/?page_size=1"
```

### 3. Projeto Django

Depois de `pip install -r requirements.txt` (entrou o `requests`) e `python manage.py migrate` (entrou `pedidos/0002_pedido_cancelamento`), preencha no `.env` o bloco do Authentik:

```
AUTHENTIK_URL=http://localhost:9000
AUTHENTIK_LOGIN_FLOW=default-authentication-flow
AUTHENTIK_API_TOKEN=a-chave-do-token
AUTHENTIK_RECOVERY_URL=http://localhost:9000/if/flow/default-recovery-flow/
```

- O `.env` tem segredos e **não vai para o Git**. O `.env.example` fica sempre com os valores vazios.
- O `runserver` só lê o `.env` ao iniciar. Depois de editar, pare (`Ctrl+C`) e suba de novo.
- No Windows, use sempre `python -m pip` em vez de `pip`, para instalar no venv.

## Como usar

| Ação | Onde |
|---|---|
| Criar conta | **Criar conta** na barra. Marque "Também quero organizar eventos" para liberar **Meus eventos** |
| Entrar e sair | **Entrar** e **Sair** na barra |
| Ativar a área de organizador | `contas/organizador/` |
| Recuperar senha | **Esqueci minha senha** na página de entrar. O e-mail chega em <http://localhost:8025> |
| Comprar | Evento → adicionar ao carrinho → **Finalizar compra** → **Confirmar pagamento** |
| Ver ingressos e pedidos | **Meus ingressos** |
| Cancelar pedido | **Meus ingressos → Meus pedidos → Cancelar pedido** (só antes do evento) |
| Marcar reembolso como feito | Admin → **Pedidos** → selecionar → ação **Marcar reembolso como feito** |

O admin (<http://localhost:8000/admin>) **não usa o Authentik**. Ele entra com a senha local do superusuário (`python manage.py createsuperuser`, com um e-mail que não seja de uma conta do site). Contas criadas pelo site não têm senha local e não entram no admin.

Para testar sem categorias cadastradas:

```bash
python manage.py shell -c "from categorias.models import Categoria; Categoria.objects.get_or_create(slug='shows', defaults={'nome': 'Shows', 'descricao': 'Categoria de teste'})"
```

## Testes

```bash
python manage.py test contas pedidos
```

Os testes não precisam do Authentik rodando, porque as chamadas a ele são simuladas. Mensagens como "Authentik fora do ar" ou "recusou definir a senha" no meio da saída vêm de testes que simulam esses erros, e não indicam falha.

## Limitações conhecidas

- **Segundo fator (MFA):** não é suportado no login pelo site. Uma conta com MFA ativado recebe uma mensagem de erro.
- **Bloqueio por tentativas:** para o Authentik, todos os logins vêm do IP do servidor Django. Um bloqueio por excesso de erros pode afetar todo mundo.
- **Recuperar senha:** abre as telas do Authentik, e não as do site.
- **SQLite:** a trava de estoque (`select_for_update`) só vale no PostgreSQL. No SQLite só a transação protege.
- **Contas antigas:** contas criadas antes desta mudança não têm usuário no Authentik. Crie no Authentik um usuário com o mesmo e-mail.
