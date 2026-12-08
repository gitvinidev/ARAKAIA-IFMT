from .models import Carrinho, ItemCarrinho


def contador_carrinho(request):
    # quantidade de ingressos no carrinho, mostrada no ícone do menu
    if 'admin' in request.path:
        return {}

    quantidade = 0
    carrinho = Carrinho.objects.filter(carrinho_id=request.session.get('carrinho_id')).first()
    if carrinho:
        for item in ItemCarrinho.objects.filter(carrinho=carrinho, ativo=True):
            quantidade += item.quantidade
    return {'contador_carrinho': quantidade}
