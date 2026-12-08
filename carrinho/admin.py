from django.contrib import admin

from .models import Carrinho, ItemCarrinho


# carrinhos e itens no admin (só consulta)
class CarrinhoAdmin(admin.ModelAdmin):
    list_display = ('carrinho_id', 'data_criacao')


class ItemCarrinhoAdmin(admin.ModelAdmin):
    list_display = ('lote', 'carrinho', 'quantidade', 'ativo')


admin.site.register(Carrinho, CarrinhoAdmin)
admin.site.register(ItemCarrinho, ItemCarrinhoAdmin)
