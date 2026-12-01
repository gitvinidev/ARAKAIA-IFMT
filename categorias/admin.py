from django.contrib import admin

from .models import Categoria


class CategoriaAdmin(admin.ModelAdmin):
    list_display = ('nome', 'slug')
    prepopulated_fields = {'slug': ('nome',)}


admin.site.register(Categoria, CategoriaAdmin)
