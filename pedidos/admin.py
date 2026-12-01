from django.contrib import admin

from .models import Ingresso, Pedido


class PedidoAdmin(admin.ModelAdmin):
    list_display = ('id', 'usuario', 'data', 'total', 'pago')


class IngressoAdmin(admin.ModelAdmin):
    list_display = ('codigo', 'lote', 'pedido', 'data_emissao')


admin.site.register(Pedido, PedidoAdmin)
admin.site.register(Ingresso, IngressoAdmin)
