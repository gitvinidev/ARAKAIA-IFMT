from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Conta


class ContaAdmin(UserAdmin):
    list_display = ('email', 'nome', 'sobrenome', 'nome_usuario', 'organizador', 'data_criacao', 'is_active')
    list_display_links = ('email', 'nome', 'sobrenome')
    readonly_fields = ('ultimo_login', 'data_criacao')
    search_fields = ('email', 'nome', 'sobrenome')
    ordering = ('-data_criacao',)
    filter_horizontal = ()
    list_filter = ()
    fieldsets = ()


admin.site.register(Conta, ContaAdmin)
