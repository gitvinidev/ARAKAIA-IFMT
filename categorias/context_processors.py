from .models import Categoria


def menu_categorias(request):
    # lista de categorias para o menu, disponível em todas as páginas
    return {'menu_categorias': Categoria.objects.all()}
