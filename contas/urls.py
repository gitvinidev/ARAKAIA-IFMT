from django.urls import path

from . import views

# Rotas da aplicação contas (/contas/)
urlpatterns = [
    path('registrar/', views.registrar, name='registrar'),
    path('login/', views.login_usuario, name='login_usuario'),
    path('logout/', views.logout_usuario, name='logout_usuario'),
    path('organizador/', views.virar_organizador, name='virar_organizador'),
]
