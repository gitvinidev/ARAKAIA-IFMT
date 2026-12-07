from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import ProtectedError, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache

from categorias.models import Categoria

from pedidos.models import Ingresso

from .forms import EventoForm, LoteForm
from .models import Evento, Lote


# ---------- Páginas públicas (caso de uso 5) ----------

# sem cache: a quantidade disponível muda a cada compra
@never_cache
def home(request, categoria_slug=None):
    """Página inicial e página de categoria: destaque + lista de próximos eventos."""
    categoria = None
    # eventos que já aconteceram não aparecem nas listas
    eventos = Evento.objects.filter(publicado=True, data__gte=timezone.now())

    # página de categoria: filtra pela categoria
    if categoria_slug is not None:
        categoria = get_object_or_404(Categoria, slug=categoria_slug)
        eventos = eventos.filter(categoria=categoria)

    # destaque só na página inicial
    destaque = None
    if categoria is None:
        # o administrador escolhe o destaque; se não houver, vale o próximo evento
        destaque = eventos.filter(destaque=True).first() or eventos.first()

    # dados enviados ao template
    contexto = {
        'destaque': destaque,
        'eventos': eventos,
        'quantidade': eventos.count(),
        'categoria': categoria,
    }
    return render(request, 'eventos/home.html', contexto)


# sem cache: a quantidade disponível muda a cada compra
@never_cache
def detalhe_evento(request, slug):
    """Página pública do evento com os lotes à venda."""
    # só eventos publicados abrem ao público
    evento = get_object_or_404(Evento, slug=slug, publicado=True)
    lotes = Lote.objects.filter(evento=evento)

    # evento e lotes para a página
    contexto = {
        'evento': evento,
        'lotes': lotes,
    }
    return render(request, 'eventos/detalhe_evento.html', contexto)


# ---------- Área do organizador (caso de uso 3) ----------

@login_required
def meus_eventos(request):
    """Lista os eventos do organizador logado."""
    # só organizador cria eventos
    if not request.user.organizador:
        messages.info(request, 'Para cadastrar eventos, ative a área de organizador na sua conta.')
        return redirect('virar_organizador')

    # eventos do organizador logado
    eventos = Evento.objects.filter(organizador=request.user)
    return render(request, 'eventos/meus_eventos.html', {'eventos': eventos})


@login_required
def painel_evento(request, id):
    """Página de lotes do evento, com as ações de editar, excluir e publicar."""
    # só o dono do evento chega aqui (extensão 1b)
    evento = get_object_or_404(Evento, id=id, organizador=request.user)
    lotes = Lote.objects.filter(evento=evento)

    # evento e lotes para a página
    contexto = {
        'evento': evento,
        'lotes': lotes,
    }
    return render(request, 'eventos/painel_evento.html', contexto)


@login_required
def participantes_evento(request, id):
    """Caso de uso 9: quem comprou ingressos, com busca por nome, e-mail ou código."""
    # lista de quem comprou ingresso; só o dono do evento vê
    evento = get_object_or_404(Evento, id=id, organizador=request.user)
    # ingressos de pedidos cancelados não contam
    ingressos = (Ingresso.objects.filter(lote__evento=evento, pedido__cancelado=False)
                 .select_related('pedido__usuario', 'lote')
                 .order_by('pedido__usuario__nome', 'pedido__usuario__sobrenome', 'id'))
    total = ingressos.count()

    # filtra por nome, sobrenome, e-mail ou código
    busca = request.GET.get('busca', '').strip()
    if busca:
        filtro = Q(pedido__usuario__nome__icontains=busca) | Q(pedido__usuario__sobrenome__icontains=busca)
        filtro |= Q(pedido__usuario__email__icontains=busca)
        filtro |= Q(codigo__icontains=busca.replace('-', '')) | Q(codigo__icontains=busca)
        ingressos = ingressos.filter(filtro)

    # lista filtrada, total e busca para a página
    contexto = {
        'evento': evento,
        'ingressos': ingressos,
        'total': total,
        'busca': busca,
    }
    return render(request, 'eventos/participantes.html', contexto)


@login_required
def novo_evento(request):
    """Caso de uso 3: cria o evento como rascunho."""
    # só organizador cria eventos
    if not request.user.organizador:
        messages.info(request, 'Para cadastrar eventos, ative a área de organizador na sua conta.')
        return redirect('virar_organizador')

    # POST: valida e salva o evento como rascunho do organizador
    if request.method == 'POST':
        form = EventoForm(request.POST, request.FILES)
        if form.is_valid():
            evento = form.save(commit=False)
            evento.organizador = request.user
            evento.publicado = False
            evento.save()
            messages.success(request, 'Evento salvo. Agora cadastre ao menos um lote de ingresso para poder publicá-lo.')
            return redirect('painel_evento', id=evento.id)
    else:
        # GET: formulário vazio
        form = EventoForm()

    # formulário e título para a página
    contexto = {
        'form': form,
        'titulo_pagina': 'Novo evento',
    }
    return render(request, 'eventos/form_evento.html', contexto)


@login_required
def editar_evento(request, id):
    """Edita os dados do evento."""
    # só o dono pode editar
    evento = get_object_or_404(Evento, id=id, organizador=request.user)

    # POST: salva as alterações
    if request.method == 'POST':
        form = EventoForm(request.POST, request.FILES, instance=evento)
        if form.is_valid():
            form.save()
            messages.success(request, 'Evento atualizado.')
            return redirect('painel_evento', id=evento.id)
    else:
        # GET: formulário preenchido
        form = EventoForm(instance=evento)

    # formulário, evento e título para a página
    contexto = {
        'form': form,
        'evento': evento,
        'titulo_pagina': 'Editar evento',
    }
    return render(request, 'eventos/form_evento.html', contexto)


@login_required
def excluir_evento(request, id):
    """Confirma (GET) e exclui (POST) o evento, se não tiver ingressos vendidos."""
    # só o dono pode excluir
    evento = get_object_or_404(Evento, id=id, organizador=request.user)

    # POST: tenta excluir
    if request.method == 'POST':
        try:
            evento.delete()
        except ProtectedError:
            # Ingresso -> Lote usa PROTECT: evento com ingresso vendido não pode ser apagado
            messages.error(request, 'Este evento já tem ingressos vendidos e não pode ser excluído. Você pode despublicá-lo.')
            return redirect('painel_evento', id=evento.id)
        messages.success(request, 'Evento excluído.')
        return redirect('meus_eventos')

    # GET: tela de confirmação
    contexto = {
        'objeto': evento,
        'tipo': 'o evento',
        'voltar': evento.id,
    }
    return render(request, 'eventos/confirmar_exclusao.html', contexto)


@login_required
def publicar_evento(request, id):
    """Publica ou despublica; só publica se houver ao menos um lote."""
    # só o dono pode publicar
    evento = get_object_or_404(Evento, id=id, organizador=request.user)

    # alterna publicado/rascunho; publicar exige ao menos um lote
    if request.method == 'POST':
        if evento.publicado:
            evento.publicado = False
            evento.save()
            messages.success(request, 'Evento despublicado. Ele não aparece mais na página inicial.')
        elif Lote.objects.filter(evento=evento).exists():
            evento.publicado = True
            evento.save()
            messages.success(request, 'Evento publicado! Ele já aparece na página inicial.')
        else:
            messages.warning(request, 'Cadastre ao menos um lote de ingresso antes de publicar o evento.')

    # volta para a página de lotes
    return redirect('painel_evento', id=evento.id)


# ---------- Lotes de ingresso (caso de uso 4) ----------

@login_required
def novo_lote(request, id):
    """Caso de uso 4: cadastra um lote no evento."""
    # só o dono pode adicionar lotes
    evento = get_object_or_404(Evento, id=id, organizador=request.user)

    # POST: salva o lote ligado ao evento
    if request.method == 'POST':
        form = LoteForm(request.POST)
        if form.is_valid():
            lote = form.save(commit=False)
            lote.evento = evento
            lote.save()
            messages.success(request, 'Lote cadastrado.')
            return redirect('painel_evento', id=evento.id)
    else:
        # GET: formulário vazio
        form = LoteForm()

    # formulário, evento e título para a página
    contexto = {
        'form': form,
        'evento': evento,
        'titulo_pagina': 'Adicionar lote',
    }
    return render(request, 'eventos/form_lote.html', contexto)


@login_required
def editar_lote(request, id):
    """Edita um lote (só do próprio organizador)."""
    # só lotes de eventos do organizador
    lote = get_object_or_404(Lote, id=id, evento__organizador=request.user)

    # POST: salva as alterações
    if request.method == 'POST':
        form = LoteForm(request.POST, instance=lote)
        if form.is_valid():
            form.save()
            messages.success(request, 'Lote atualizado.')
            return redirect('painel_evento', id=lote.evento.id)
    else:
        # GET: formulário preenchido
        form = LoteForm(instance=lote)

    # formulário, evento e título para a página
    contexto = {
        'form': form,
        'evento': lote.evento,
        'titulo_pagina': 'Editar lote',
    }
    return render(request, 'eventos/form_lote.html', contexto)


@login_required
def excluir_lote(request, id):
    """Exclui o lote, se não tiver ingressos vendidos."""
    # só lotes de eventos do organizador
    lote = get_object_or_404(Lote, id=id, evento__organizador=request.user)
    evento = lote.evento

    # POST: tenta excluir (lote com venda é protegido)
    if request.method == 'POST':
        try:
            lote.delete()
        except ProtectedError:
            messages.error(request, 'Este lote já tem ingressos vendidos e não pode ser excluído.')
            return redirect('painel_evento', id=evento.id)

        # evento publicado precisa ter ao menos um lote
        if evento.publicado and not Lote.objects.filter(evento=evento).exists():
            evento.publicado = False
            evento.save()
            messages.warning(request, 'O evento ficou sem lotes e foi despublicado.')
        messages.success(request, 'Lote excluído.')
        return redirect('painel_evento', id=evento.id)

    # GET: tela de confirmação
    contexto = {
        'objeto': lote,
        'tipo': 'o lote',
        'voltar': evento.id,
    }
    return render(request, 'eventos/confirmar_exclusao.html', contexto)
