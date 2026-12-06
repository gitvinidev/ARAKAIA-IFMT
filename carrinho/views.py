from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from eventos.models import Lote

from .models import Carrinho, ItemCarrinho


def _carrinho_id(request):
    """Id do carrinho guardado na sessão do navegador.

    O auth.login troca a chave da sessão (session_key), mas mantém os dados dela.
    Por isso o id fica guardado dentro da sessão: o carrinho montado antes do login
    continua o mesmo depois que o participante entra para finalizar a compra.
    """
    if 'carrinho_id' not in request.session:
        if not request.session.session_key:
            request.session.create()
        request.session['carrinho_id'] = request.session.session_key
    return request.session['carrinho_id']


def itens_do_carrinho(request):
    """Itens ativos do carrinho da sessão e o valor total (usado também em pedidos)."""
    # busca os itens do carrinho da sessão (ou nenhum)
    try:
        carrinho = Carrinho.objects.get(carrinho_id=_carrinho_id(request))
        itens = ItemCarrinho.objects.filter(carrinho=carrinho, ativo=True)
    except Carrinho.DoesNotExist:
        itens = ItemCarrinho.objects.none()

    # soma os subtotais
    total = 0
    for item in itens:
        total += item.subtotal()
    return itens, total


def adicionar_carrinho(request, lote_id):
    """Caso de uso 6: soma 1 ingresso do lote, respeitando data, virada de lote e estoque."""
    # só lotes de eventos publicados
    lote = get_object_or_404(Lote, id=lote_id, evento__publicado=True)

    # evento que já passou não vende
    if lote.evento.encerrado():
        messages.warning(request, f'O evento "{lote.evento.titulo}" já aconteceu.')
        return redirect('detalhe_evento', slug=lote.evento.slug)

    # lote da virada só vende depois que o anterior esgota
    if not lote.liberado():
        messages.warning(request, f'O lote "{lote.nome}" só será liberado quando o lote anterior esgotar.')
        return redirect('detalhe_evento', slug=lote.evento.slug)

    # pega (ou cria) o carrinho da sessão
    carrinho, criado = Carrinho.objects.get_or_create(carrinho_id=_carrinho_id(request))

    # já no carrinho: soma 1 se houver estoque; senão, cria o item
    try:
        item = ItemCarrinho.objects.get(lote=lote, carrinho=carrinho)
        if item.quantidade < lote.quantidade:
            item.quantidade += 1
            item.save()
        else:
            messages.warning(request, f'Só há {lote.quantidade} ingresso(s) disponível(is) no lote "{lote.nome}".')
    except ItemCarrinho.DoesNotExist:
        if lote.esgotado():
            messages.warning(request, f'O lote "{lote.nome}" está esgotado.')
        else:
            ItemCarrinho.objects.create(lote=lote, carrinho=carrinho, quantidade=1)

    return redirect('ver_carrinho')


def diminuir_carrinho(request, lote_id):
    """Tira 1 ingresso; com 1, remove o item."""
    # acha o item no carrinho da sessão
    carrinho = get_object_or_404(Carrinho, carrinho_id=_carrinho_id(request))
    item = get_object_or_404(ItemCarrinho, lote_id=lote_id, carrinho=carrinho)

    # diminui 1 ou remove o último
    if item.quantidade > 1:
        item.quantidade -= 1
        item.save()
    else:
        item.delete()
    return redirect('ver_carrinho')


def remover_item(request, lote_id):
    """Remove o lote inteiro do carrinho."""
    # acha o item e remove
    carrinho = get_object_or_404(Carrinho, carrinho_id=_carrinho_id(request))
    item = get_object_or_404(ItemCarrinho, lote_id=lote_id, carrinho=carrinho)
    item.delete()
    return redirect('ver_carrinho')


def ver_carrinho(request):
    """Página do carrinho com subtotal e total."""
    # itens e total para a página
    itens, total = itens_do_carrinho(request)

    contexto = {
        'itens': itens,
        'total': total,
    }
    return render(request, 'carrinho/carrinho.html', contexto)
