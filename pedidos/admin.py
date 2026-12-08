from django.contrib import admin

from .models import Ingresso, Pedido


# ingressos aparecem dentro do pedido no admin, só para leitura
class IngressoInline(admin.TabularInline):
    model = Ingresso
    readonly_fields = ('lote', 'codigo', 'qrcode', 'data_emissao')
    extra = 0
    can_delete = False


class PedidoAdmin(admin.ModelAdmin):
    list_display = ('id', 'usuario', 'data', 'total', 'pago', 'cancelado', 'reembolso')
    list_filter = ('pago', 'cancelado', 'reembolso')
    inlines = [IngressoInline]
    actions = ['marcar_reembolso_feito']

    @admin.action(description='Marcar reembolso como feito')
    def marcar_reembolso_feito(self, request, queryset):
        # o reembolso é simulado: o administrador só registra que foi feito
        atualizados = queryset.filter(cancelado=True, reembolso='solicitado').update(reembolso='reembolsado')
        self.message_user(request, f'{atualizados} reembolso(s) marcado(s) como feito(s).')


class IngressoAdmin(admin.ModelAdmin):
    list_display = ('codigo', 'lote', 'pedido', 'data_emissao')
    readonly_fields = ('codigo', 'qrcode', 'data_emissao')


admin.site.register(Pedido, PedidoAdmin)
admin.site.register(Ingresso, IngressoAdmin)
