from django.urls import path

from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('categoria/<slug:categoria_slug>/', views.home, name='eventos_por_categoria'),

    # área do organizador
    path('eventos/meus/', views.meus_eventos, name='meus_eventos'),
    path('eventos/novo/', views.novo_evento, name='novo_evento'),
    path('eventos/<int:id>/painel/', views.painel_evento, name='painel_evento'),
    path('eventos/<int:id>/participantes/', views.participantes_evento, name='participantes_evento'),
    path('eventos/<int:id>/editar/', views.editar_evento, name='editar_evento'),
    path('eventos/<int:id>/excluir/', views.excluir_evento, name='excluir_evento'),
    path('eventos/<int:id>/publicar/', views.publicar_evento, name='publicar_evento'),
    path('eventos/<int:id>/lotes/novo/', views.novo_lote, name='novo_lote'),
    path('eventos/lotes/<int:id>/editar/', views.editar_lote, name='editar_lote'),
    path('eventos/lotes/<int:id>/excluir/', views.excluir_lote, name='excluir_lote'),

    # detalhes do evento pelo slug (fica por último)
    path('eventos/<slug:slug>/', views.detalhe_evento, name='detalhe_evento'),
]
