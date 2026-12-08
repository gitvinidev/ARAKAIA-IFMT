# Contas e pedidos

> **Situação:** implementado nos PRs #25 (contas, pedidos e Authentik) e #26 (integração com
> eventos e visual das telas). Este guia foi o plano da implementação; o funcionamento
> atual e a configuração do Authentik estão em `docs/authentik.md`.

O que precisa ser programado nas aplicações `contas` e `pedidos`, e onde elas se
encontram com `eventos` e `carrinho`. Os models já estão prontos; falta o resto.

| Aplicação | Casos de uso |
|---|---|
| `contas` | Cadastrar-se e fazer login, Recuperar senha |
| `pedidos` | Comprar ingresso (finalização: resumo e pagamento), Visualizar meus ingressos, Cancelar compra e solicitar reembolso |

`eventos`, `carrinho` e `categorias` ficam comigo (Marcus), incluindo o carrinho do
Comprar ingresso.

Referências: diagrama de classes (`docs/modelagem/classes/`), diagrama de sequência
do Comprar ingresso, parte 2 (`docs/modelagem/sequencia/seq_uc6_comprar_ingresso_parte2_finalizar.png`)
e o comentário no topo de cada template, que diz qual view usa e quais variáveis
ela precisa mandar.

## Primeiro passo: as rotas

O `base.html` inclui a `navbar.html`, que usa os nomes de URL das duas partes
(`home`, `ver_carrinho`, `meus_ingressos`, `meus_eventos`, `login_usuario`,
`registrar`, `logout_usuario`). Enquanto um desses nomes não existir, qualquer página
dá erro `NoReverseMatch`.

Por isso, cada um de nós cria primeiro o `urls.py` da sua aplicação com todos os nomes,
apontando para views simples, e manda para a `develop`. Depois cada um preenche as
suas views sem travar o outro.

```python
# exemplo de view provisória
from django.http import HttpResponse

def meus_ingressos(request):
    return HttpResponse('Em construção')
```

## Aplicação contas

### Rotas

| Nome | Caminho | View | Template |
|---|---|---|---|
| `registrar` | `contas/registrar/` | `registrar` | `contas/registrar.html` |
| `login_usuario` | `contas/login/` | `login_usuario` | `contas/login.html` |
| `logout_usuario` | `contas/logout/` | `logout_usuario` | (redireciona) |

O `settings.py` já tem `LOGIN_URL = 'login_usuario'`, então o `@login_required` manda
para essa rota com `?next=` no endereço.

### RegistroForm (`contas/forms.py`)

- `ModelForm` de `Conta` com `fields = ['nome', 'sobrenome', 'email', 'telefone', 'organizador']`.
- Dois campos a mais: `senha` e `confirmar_senha`, os dois `CharField(widget=forms.PasswordInput)`.
- `__init__`: coloca `class="form-control"` e um placeholder em todos os campos, menos
  em `organizador`, que é checkbox e leva `class="form-check-input"`.
- `clean()`: se `senha` e `confirmar_senha` forem diferentes, levanta
  `forms.ValidationError('As senhas não conferem.')`. O template mostra esse erro em
  `form.non_field_errors`.

### registrar

1. GET: mostra o formulário vazio.
2. POST com formulário válido:
   - `nome_usuario` não está no formulário: gerar a partir do e-mail
     (`email.split('@')[0]`) e, se já existir, acrescentar um número.
   - Criar com `Conta.objects.create_user(nome, sobrenome, nome_usuario, email, password=senha)`.
   - Preencher `telefone` e `organizador` e salvar.
   - `messages.success` e redirecionar para `login_usuario`.
3. POST inválido: devolver o template com o formulário e os erros.

### login_usuario

O template envia `email`, `senha` e `next` por POST. Não usa formulário do Django.

```python
from django.contrib import auth, messages

usuario = auth.authenticate(request, email=email, password=senha)
if usuario is not None:
    auth.login(request, usuario)
    return redirect(request.POST.get('next') or 'home')
messages.error(request, 'E-mail ou senha inválidos.')
```

Como `Conta` usa `USERNAME_FIELD = 'email'`, o `authenticate` recebe `email=` em vez
de `username=`. Use `url_has_allowed_host_and_scheme` antes de redirecionar para o
`next`, para não aceitar endereço de fora do site.

### logout_usuario

`@login_required`, `auth.logout(request)`, `messages.success` e redirecionar para
`home`.

### Recuperar senha

Depende de uma decisão nossa: usar ou não o Authentik no login.

**Sem Authentik: views prontas do Django.** São views de classe, mas já vêm prontas;
só configuramos os templates.

```python
# contas/urls.py
from django.contrib.auth import views as auth_views

path('senha/esqueci/', auth_views.PasswordResetView.as_view(
    template_name='contas/senha_esqueci.html'), name='password_reset'),
path('senha/enviado/', auth_views.PasswordResetDoneView.as_view(
    template_name='contas/senha_enviado.html'), name='password_reset_done'),
path('senha/nova/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(
    template_name='contas/senha_nova.html'), name='password_reset_confirm'),
path('senha/alterada/', auth_views.PasswordResetCompleteView.as_view(
    template_name='contas/senha_alterada.html'), name='password_reset_complete'),
```

- Os nomes têm que ser exatamente esses, porque as views do Django procuram por eles.
- No `settings.py`, durante o desenvolvimento, o e-mail sai no terminal:
  `EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'`.
- Criar os 4 templates em `templates/contas/` herdando de `base.html`.
- Colocar o link "Esqueci minha senha" no `contas/login.html`, apontando para
  `{% url 'password_reset' %}`.

**Com Authentik:** a recuperação é um fluxo configurado no painel do Authentik. No
Django, o link "Esqueci minha senha" só aponta para o endereço desse fluxo.

## Aplicação pedidos

### Rotas

| Nome | Caminho | View | Template |
|---|---|---|---|
| `finalizar_compra` | `pedidos/finalizar/` | `finalizar_compra` | `pedidos/resumo_pedido.html` |
| `confirmar_pagamento` | `pedidos/confirmar/` | `confirmar_pagamento` | (redireciona) |
| `confirmacao` | `pedidos/confirmacao/<int:pedido_id>/` | `confirmacao` | `pedidos/confirmacao.html` |
| `meus_ingressos` | `pedidos/meus-ingressos/` | `meus_ingressos` | `pedidos/meus_ingressos.html` |
| `cancelar_pedido` | `pedidos/cancelar/<int:pedido_id>/` | `cancelar_pedido` | (redireciona) |

Todas com `@login_required`.

### finalizar_compra

1. Pegar os itens com a função do carrinho (ver "Pontos de contato").
2. Carrinho vazio: redirecionar para `ver_carrinho`.
3. Renderizar `resumo_pedido.html` com `itens` e `total`.

### confirmar_pagamento

Só aceita POST (`@require_POST`). É o passo que segue o diagrama de sequência:

1. Abrir `transaction.atomic()`.
2. Para cada item, buscar o lote com `Lote.objects.select_for_update().get(id=...)`.
   O `select_for_update` trava a linha no PostgreSQL até o fim da transação, então
   duas compras ao mesmo tempo não vendem o mesmo ingresso.
3. Se algum lote tiver `quantidade` menor que a do item: `messages.error` com o nome
   do lote e redirecionar para `finalizar_compra`, sem criar nada.
4. Criar o `Pedido` com `usuario=request.user`, `total` e `pago=True` (o pagamento é
   simulado).
5. Para cada item, criar um `Ingresso` por unidade (`quantidade` vezes) e diminuir
   `lote.quantidade`. O `save()` do `Ingresso` já gera o código e o QR code.
6. Apagar os itens do carrinho.
7. Redirecionar para `confirmacao` com o id do pedido.

### confirmacao

`get_object_or_404(Pedido, id=pedido_id, usuario=request.user)`, para ninguém ver o
pedido de outra pessoa. Manda `pedido` e `ingressos` (`pedido.ingresso_set.select_related('lote__evento')`).

### meus_ingressos

```python
ingressos = (Ingresso.objects
             .filter(pedido__usuario=request.user)
             .select_related('lote__evento', 'pedido')
             .order_by('lote__evento__data'))
```

O template mostra a imagem de `ingresso.qrcode.url`, que fica na pasta `media`. Em
desenvolvimento o `arakaia/urls.py` já serve essa pasta.

### Cancelar compra e solicitar reembolso

Precisa de campos novos no `Pedido`, numa migration nova em `pedidos`:

```python
REEMBOLSO = [
    ('', 'Sem reembolso'),
    ('solicitado', 'Reembolso solicitado'),
    ('reembolsado', 'Reembolsado'),
]

cancelado = models.BooleanField(default=False)
data_cancelamento = models.DateTimeField(null=True, blank=True)
reembolso = models.CharField(max_length=20, choices=REEMBOLSO, blank=True)

def pode_cancelar(self):
    """Só cancela pedido ativo de evento que ainda não aconteceu."""
    if self.cancelado:
        return False
    return not self.ingresso_set.filter(lote__evento__data__lte=timezone.now()).exists()
```

Regras:

- Só o dono cancela, e só se `pode_cancelar()` for verdadeiro. A view recusa no
  servidor também, não basta esconder o botão.
- Ao cancelar, dentro de `transaction.atomic()`: devolver ao lote a quantidade de
  ingressos do pedido, marcar `cancelado=True`, `data_cancelamento=timezone.now()` e
  `reembolso='solicitado'`.
- Os ingressos de pedido cancelado continuam no banco (o `PROTECT` do lote não deixa
  apagar), mas aparecem como cancelados em "Meus ingressos", sem QR code.
- O reembolso é simulado: o administrador marca como feito no admin. Uma ação no
  `PedidoAdmin` ("Marcar reembolso como feito") muda `reembolso` para `'reembolsado'`.
- No template `meus_ingressos.html`: mostrar a situação do pedido e um formulário POST
  com `{% csrf_token %}` e o botão "Cancelar pedido" quando `pode_cancelar` for
  verdadeiro.

## Pontos de contato com eventos e carrinho

1. **Itens do carrinho.** O carrinho tem uma função que devolve os itens ativos e
   o total da sessão atual: `itens, total = itens_do_carrinho(request)`, em
   `carrinho/views.py`. O `finalizar_compra` e o `confirmar_pagamento` usam essa
   função em vez de consultar o carrinho direto.
2. **Carrinho depois do login.** O `auth.login` troca a chave da sessão
   (`session_key`) por segurança, mas mantém os dados guardados nela. Por isso o
   `_carrinho_id` do carrinho guarda o próprio id dentro da sessão
   (`request.session['carrinho_id']`) em vez de usar a `session_key`. Assim o
   carrinho continua o mesmo depois que o participante entra para finalizar a compra.
   O `login_usuario` só precisa chamar `auth.login`; não precisa mexer no carrinho.
3. **Model Pedido.** Só a aplicação `pedidos` mexe nele. Os campos do cancelamento
   entram numa migration própria; antes de criar, dar `git pull` na `develop` para
   não gerar duas migrations com o mesmo número.
4. **navbar.html.** É compartilhada. Mudanças nela vão em pull request separado e
   pequeno.
5. **Nomes de URL de eventos e carrinho (minha parte) que não podem mudar:** `detalhe_evento` e
   `eventos_por_categoria` (nos `get_url()` dos models), `home`, `ver_carrinho`,
   `adicionar_carrinho`, `diminuir_carrinho` e `remover_item`.

## O que mudou em eventos, carrinho e categorias

Essas três aplicações já estão programadas, com as funcionalidades que entraram na
versão 2.1 do Documento de Visão. O que afeta `contas` e `pedidos`:

1. **Virada de lote.** O `Lote` ganhou o campo `apos_anterior` e o método
   `liberado()`: um lote marcado só é vendido depois que o lote anterior esgota.
2. **Eventos encerrados.** O `Evento` ganhou o método `encerrado()`: depois da data,
   o evento sai das listas e o carrinho não aceita mais ingressos dele.
3. **Destaque.** O `Evento` ganhou o campo `destaque`, marcado pelo administrador.
4. **Lista de participantes.** O organizador vê quem comprou ingressos para o evento
   dele (`eventos/<id>/participantes/`), lendo `Ingresso` e `Pedido` sem alterar nada.
5. **Categoria sem imagem.** O campo `imagem` da `Categoria` saiu; o ícone vem do slug.

Migrations novas: `categorias/0002_remove_categoria_imagem` e
`eventos/0002_evento_destaque_lote_apos_anterior`. Depois do `git pull`, rodar
`python manage.py migrate`.

### O que falta em contas e pedidos por causa disso

- **confirmar_pagamento:** além da quantidade, recusar o item se
  `not lote.evento.publicado`, `lote.evento.encerrado()` ou `not lote.liberado()`,
  com `messages.error` explicando o motivo e voltando para `finalizar_compra`, como
  já acontece quando falta quantidade.
- **meus_ingressos:** separar os ingressos em próximos (`lote__evento__data__gte=agora`,
  do mais perto para o mais longe) e já realizados (do mais recente para o mais antigo).
  Os realizados aparecem com o selo "Realizado" e sem o botão do QR code.
- **virar_organizador** (`contas/organizador/`, nome `virar_organizador`): quem já tem
  conta de participante ativa a área de organizador na mesma conta, com uma tela de
  confirmação (GET) e `request.user.organizador = True` no POST, redirecionando para
  `meus_eventos`. Template `contas/virar_organizador.html`.
- Quando a rota `virar_organizador` existir, trocar dois pontos provisórios de
  `eventos`: o redirecionamento de `meus_eventos` e `novo_evento` para participante
  (hoje vai para `home`) e o botão "Quero vender ingressos" da `home.html` (hoje só
  aparece para quem não está logado e leva ao `registrar`).
- **Estilo.** O `static/css/arakaia.css` foi trocado pela versão nova do visual. Os
  templates de `contas` e `pedidos` continuam funcionando; vale revisar o visual deles.

### Rotas de contas e pedidos que eventos usa

O `navbar.html` e os templates de eventos e carrinho usam `login_usuario`,
`logout_usuario`, `registrar`, `meus_ingressos`, `finalizar_compra` e
`confirmar_pagamento`. Enquanto esses nomes não existirem, as páginas dão
`NoReverseMatch`. Os testes de `eventos`, `carrinho` e `categorias` usam rotas
provisórias (em `eventos/tests.py`) e não dependem disso.

## Testes

Cada view nova ganha pelo menos um teste em `contas/tests.py` ou `pedidos/tests.py`:

- cadastro cria a conta e senhas diferentes mostram erro;
- login com e-mail certo entra e com senha errada mostra mensagem;
- páginas de pedidos sem login redirecionam para `login_usuario`;
- confirmar pagamento cria o pedido, os ingressos e diminui a quantidade do lote;
- confirmar pagamento sem quantidade suficiente não cria nada;
- um usuário não vê a confirmação nem os ingressos de outro;
- cancelar devolve a quantidade ao lote e não deixa cancelar evento que já passou.
