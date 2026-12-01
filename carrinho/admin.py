from django.contrib import admin

from .models import Carrinho, ItemCarrinho


class CarrinhoAdmin(admin.ModelAdmin):
    list_display = ('carrinho_id', 'data_criacao')


class ItemCarrinhoAdmin(admin.ModelAdmin):
    list_display = ('lote', 'carrinho', 'quantidade', 'ativo')


admin.site.register(Carrinho, CarrinhoAdmin)
admin.site.register(ItemCarrinho, ItemCarrinhoAdmin)
