from django.contrib import admin

from .models import Evento, Lote


# lotes editados dentro da página do evento no admin
class LoteInline(admin.TabularInline):
    model = Lote
    extra = 1


class EventoAdmin(admin.ModelAdmin):
    prepopulated_fields = {'slug': ('titulo',)}
    list_display = ('titulo', 'categoria', 'data', 'cidade', 'organizador', 'publicado', 'destaque')
    list_editable = ('destaque',)  # o admin marca o destaque direto na lista
    list_filter = ('publicado', 'destaque', 'categoria')
    inlines = [LoteInline]


class LoteAdmin(admin.ModelAdmin):
    list_display = ('nome', 'evento', 'preco', 'quantidade')


admin.site.register(Evento, EventoAdmin)
admin.site.register(Lote, LoteAdmin)
