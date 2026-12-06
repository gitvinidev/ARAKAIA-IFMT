from django.urls import path

from . import views

# endereços de /carrinho/
urlpatterns = [
    path('', views.ver_carrinho, name='ver_carrinho'),
    path('adicionar/<int:lote_id>/', views.adicionar_carrinho, name='adicionar_carrinho'),
    path('diminuir/<int:lote_id>/', views.diminuir_carrinho, name='diminuir_carrinho'),
    path('remover/<int:lote_id>/', views.remover_item, name='remover_item'),
]
