from django.contrib import admin

from .models import Evento, Lote


class EventoAdmin(admin.ModelAdmin):
    list_display = ('titulo', 'categoria', 'organizador', 'data', 'cidade', 'publicado')
    list_filter = ('publicado', 'categoria')
    prepopulated_fields = {'slug': ('titulo',)}


class LoteAdmin(admin.ModelAdmin):
    list_display = ('nome', 'evento', 'preco', 'quantidade')


admin.site.register(Evento, EventoAdmin)
admin.site.register(Lote, LoteAdmin)
