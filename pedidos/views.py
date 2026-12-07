from collections import defaultdict

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, F
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from carrinho.models import ItemCarrinho
from carrinho.views import itens_do_carrinho
from eventos.models import Lote

from .models import Ingresso, Pedido


@login_required
def finalizar_compra(request):
    """Caso de uso 6: resumo do pedido (exige login)."""
    # carrinho vazio volta para o carrinho
    itens, total = itens_do_carrinho(request)
    if not itens:
        messages.warning(request, 'Seu carrinho está vazio.')
        return redirect('ver_carrinho')

    # itens e total para a tela de resumo
    contexto = {
        'itens': itens,
        'total': total,
    }
    return render(request, 'pedidos/resumo_pedido.html', contexto)


@login_required
@require_POST
def confirmar_pagamento(request):
    """Confere estoque, cria o pedido, baixa a quantidade dos lotes e emite os ingressos.

    Tudo acontece numa transação: se algo falhar no meio, nada é gravado. Os lotes ficam
    travados até o fim (select_for_update), então duas compras ao mesmo tempo não vendem
    o mesmo ingresso (a trava vale no PostgreSQL; o SQLite ignora, mas a transação vale).
    """
    # carrinho vazio volta para o carrinho
    itens, _ = itens_do_carrinho(request)
    itens = list(itens)
    if not itens:
        messages.warning(request, 'Seu carrinho está vazio.')
        return redirect('ver_carrinho')

    # quantos ingressos de cada lote o carrinho pede
    pedido_por_lote = defaultdict(int)
    for item in itens:
        pedido_por_lote[item.lote_id] += item.quantidade

    with transaction.atomic():
        # trava os lotes (sempre na mesma ordem, para duas compras não travarem uma à outra)
        lotes = {
            lote.id: lote
            for lote in Lote.objects.select_for_update().filter(id__in=list(pedido_por_lote)).order_by('id')
        }

        # 1) confere tudo de novo, já com os lotes travados (extensão 8a)
        erros = []
        for lote_id, quantidade in pedido_por_lote.items():
            lote = lotes.get(lote_id)
            if lote is None:
                erros.append('Um dos ingressos do carrinho não existe mais. Remova-o do carrinho.')
            elif not lote.evento.publicado or lote.evento.encerrado():
                erros.append(f'O evento "{lote.evento.titulo}" não está mais à venda. Remova-o do carrinho.')
            elif not lote.liberado():
                erros.append(f'O lote "{lote}" ainda não está à venda. Remova-o do carrinho.')
            elif quantidade > lote.quantidade:
                erros.append(f'O lote "{lote}" tem só {lote.quantidade} ingresso(s) disponível(is). Ajuste a quantidade.')

        # algum problema: não grava nada e volta ao resumo com os avisos
        if erros:
            for erro in erros:
                messages.error(request, erro)
            return redirect('finalizar_compra')

        # 2) pagamento simulado: registra o pedido já como pago (total com o preço atual dos lotes)
        total = sum(lotes[item.lote_id].preco * item.quantidade for item in itens)
        pedido = Pedido.objects.create(usuario=request.user, total=total, pago=True)

        # baixa o estoque de cada lote e emite um ingresso (com código e QR code) por unidade
        for lote_id, quantidade in pedido_por_lote.items():
            lote = lotes[lote_id]
            lote.quantidade -= quantidade
            lote.save(update_fields=['quantidade'])
            for _ in range(quantidade):
                Ingresso.objects.create(pedido=pedido, lote=lote)

        # 3) esvazia o carrinho
        ItemCarrinho.objects.filter(id__in=[item.id for item in itens]).delete()

    # avisa e mostra a confirmação
    messages.success(request, 'Pagamento confirmado! Seus ingressos foram emitidos.')
    return redirect('confirmacao', pedido_id=pedido.id)


@login_required
def confirmacao(request, pedido_id):
    """Página de confirmação com os ingressos do pedido."""
    # só o dono do pedido vê
    pedido = get_object_or_404(Pedido, id=pedido_id, usuario=request.user)
    ingressos = pedido.ingresso_set.select_related('lote__evento')

    # pedido e ingressos para a página
    contexto = {
        'pedido': pedido,
        'ingressos': ingressos,
    }
    return render(request, 'pedidos/confirmacao.html', contexto)


@login_required
def meus_ingressos(request):
    """Caso de uso 8: ingressos do participante (próximos, já realizados e cancelados) e seus pedidos."""
    # todos os ingressos do usuário logado
    ingressos = Ingresso.objects.filter(pedido__usuario=request.user).select_related('lote__evento', 'pedido')
    validos = ingressos.filter(pedido__cancelado=False)
    agora = timezone.now()
    # próximos: do mais perto para o mais longe; passados: do mais recente para o mais antigo
    proximos = validos.filter(lote__evento__data__gte=agora).order_by('lote__evento__data', 'id')
    passados = validos.filter(lote__evento__data__lt=agora).order_by('-lote__evento__data', 'id')
    # ingressos de pedidos cancelados continuam no histórico, sem QR code
    cancelados = ingressos.filter(pedido__cancelado=True).order_by('-pedido__data_cancelamento', 'id')
    # pedidos com a quantidade de ingressos de cada um (botão de cancelar fica aqui)
    pedidos = Pedido.objects.filter(usuario=request.user).annotate(qtd_ingressos=Count('ingresso'))

    # listas e total para a página
    contexto = {
        'proximos': proximos,
        'passados': passados,
        'cancelados': cancelados,
        'pedidos': pedidos,
        'total': ingressos.count(),
    }
    return render(request, 'pedidos/meus_ingressos.html', contexto)


@login_required
@require_POST
def cancelar_pedido(request, pedido_id):
    """Cancela o pedido do usuário, devolve os ingressos ao estoque e pede o reembolso (simulado)."""
    with transaction.atomic():
        # trava o pedido: dois cliques seguidos não devolvem o estoque duas vezes
        pedido = get_object_or_404(Pedido.objects.select_for_update(), id=pedido_id, usuario=request.user)

        # a regra vale no servidor também, não só no botão
        if not pedido.pode_cancelar():
            messages.error(request, 'Este pedido não pode mais ser cancelado.')
            return redirect('meus_ingressos')

        # devolve ao estoque de cada lote a quantidade de ingressos do pedido
        por_lote = Ingresso.objects.filter(pedido=pedido).order_by().values('lote').annotate(qtd=Count('id'))
        for linha in por_lote:
            Lote.objects.filter(id=linha['lote']).update(quantidade=F('quantidade') + linha['qtd'])

        # marca o cancelamento; pedido de ingresso gratuito não tem o que reembolsar
        pedido.cancelado = True
        pedido.data_cancelamento = timezone.now()
        pedido.reembolso = 'solicitado' if pedido.total > 0 else ''
        pedido.save(update_fields=['cancelado', 'data_cancelamento', 'reembolso'])

    messages.success(request, f'Pedido nº {pedido.id} cancelado.' + (' Reembolso solicitado.' if pedido.reembolso else ''))
    return redirect('meus_ingressos')
