from django.conf import settings
from django.contrib import auth, messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme, urlencode

from . import authentik
from .forms import RegistroForm
from .models import Conta


def _proximo_seguro(request, proximo):
    """Devolve o 'next' só se for um endereço do próprio site (senão, vazio)."""
    if proximo and url_has_allowed_host_and_scheme(proximo, allowed_hosts={request.get_host()}):
        return proximo
    return ''


def _novo_nome_usuario(email):
    """Nome de usuário gerado a partir do e-mail; se já existir, acrescenta um número."""
    nome_usuario = email.split('@')[0][:40]
    base = nome_usuario
    numero = 1
    while Conta.objects.filter(nome_usuario=nome_usuario).exists():
        numero += 1
        nome_usuario = f'{base}{numero}'
    return nome_usuario


def _conta_do_authentik(dados):
    """Acha a conta pelo e-mail que o Authentik confirmou; se não existir, cria uma."""
    email = (dados.get('email') or '').strip()
    if not email:
        return None
    conta = Conta.objects.filter(email__iexact=email).first()
    if conta is not None:
        return conta

    # usuário criado direto no Authentik: o nome completo vem em uma só parte
    partes = (dados.get('name') or '').split() or [email.split('@')[0]]
    return Conta.objects.create_user(
        nome=partes[0][:50],
        sobrenome=' '.join(partes[1:])[:50],
        nome_usuario=_novo_nome_usuario(email),
        email=email,
    )  # sem senha local: quem guarda a senha é o Authentik


def registrar(request):
    """Caso de uso 1: cria o usuário no Authentik (que guarda a senha) e a conta no site."""
    # POST: valida o formulário e cria a conta
    if request.method == 'POST':
        form = RegistroForm(request.POST)
        if form.is_valid():
            dados = form.cleaned_data
            try:
                pk_authentik = authentik.criar_usuario(
                    email=dados['email'],
                    nome_completo=f"{dados['nome']} {dados['sobrenome']}",
                    senha=dados['senha'],
                )
            except authentik.UsuarioJaExiste as erro:
                form.add_error('email', str(erro))
            except authentik.AuthentikErro as erro:
                messages.error(request, str(erro))
            else:
                try:
                    conta = Conta.objects.create_user(
                        nome=dados['nome'],
                        sobrenome=dados['sobrenome'],
                        nome_usuario=_novo_nome_usuario(dados['email']),
                        email=dados['email'],
                    )
                    # dados que o create_user não recebe
                    conta.telefone = dados['telefone']
                    conta.organizador = dados['organizador']
                    conta.save()
                except Exception:
                    # não deixa um usuário órfão no Authentik
                    authentik.remover_usuario(pk_authentik)
                    raise

                # avisa e manda para o login, mantendo a página de origem
                messages.success(request, 'Conta criada com sucesso! Entre com seu e-mail e senha.')
                destino = reverse('login_usuario')
                proximo = _proximo_seguro(request, request.POST.get('next'))
                return redirect(f"{destino}?{urlencode({'next': proximo})}" if proximo else destino)
    else:
        # GET: formulário vazio
        form = RegistroForm()

    contexto = {
        'form': form,
        'next': request.POST.get('next') or request.GET.get('next', ''),
    }
    return render(request, 'contas/registrar.html', contexto)


def login_usuario(request):
    """Caso de uso 1: login por e-mail e senha na tela do site; quem confere a senha é o Authentik."""
    email = ''
    # POST: confere e-mail e senha no Authentik
    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        senha = request.POST.get('senha', '')
        try:
            dados = authentik.autenticar(email, senha) if email and senha else None
        except authentik.AuthentikErro as erro:
            messages.error(request, str(erro))
        else:
            conta = _conta_do_authentik(dados) if dados else None
            # dados certos e conta ativa: entra e volta para a página de origem.
            # O carrinho continua o mesmo: o id dele fica guardado na sessão (carrinho/views.py).
            if conta is not None and conta.is_active:
                auth.login(request, conta)
                conta.ultimo_login = timezone.now()
                conta.save(update_fields=['ultimo_login'])
                messages.success(request, f'Olá, {conta.nome}! Você entrou no Arakaia.')
                return redirect(_proximo_seguro(request, request.POST.get('next')) or 'home')
            # mesma mensagem para e-mail inexistente e senha errada
            messages.error(request, 'E-mail ou senha inválidos.')

    contexto = {
        'next': request.POST.get('next') or request.GET.get('next', ''),
        'email': email,
        'recuperar_senha_url': settings.AUTHENTIK_RECOVERY_URL,
    }
    return render(request, 'contas/login.html', contexto)


@login_required
def logout_usuario(request):
    """Encerra a sessão e volta para a página inicial."""
    auth.logout(request)
    messages.success(request, 'Você saiu da sua conta.')
    return redirect('home')


@login_required
def virar_organizador(request):
    """Participante ativa a área de organizador na mesma conta."""
    if request.user.organizador:
        return redirect('meus_eventos')

    # POST: marca a conta como organizador
    if request.method == 'POST':
        request.user.organizador = True
        request.user.save(update_fields=['organizador'])
        messages.success(request, 'Pronto! Sua conta agora também é de organizador. Crie seu primeiro evento.')
        return redirect('meus_eventos')

    # GET: tela de confirmação
    return render(request, 'contas/virar_organizador.html')
