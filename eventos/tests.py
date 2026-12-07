from datetime import timedelta

from django.contrib.auth import get_user_model
from django.http import HttpResponse
from django.test import TestCase, override_settings
from django.urls import include, path
from django.utils import timezone

from categorias.models import Categoria

from .models import Evento


def criar_evento(titulo='Noite de Rasqueado', dias=10, publicado=False, organizador=None):
    if organizador is None:
        organizador, _ = get_user_model().objects.get_or_create(
            email='org@exemplo.com',
            defaults={'nome': 'Org', 'sobrenome': 'Teste', 'nome_usuario': 'org', 'organizador': True},
        )
    categoria, _ = Categoria.objects.get_or_create(nome='Música', slug='musica')
    return Evento.objects.create(
        titulo=titulo, descricao='Descrição', data=timezone.now() + timedelta(days=dias),
        local='Casa do Parque', cidade='Cuiabá', categoria=categoria, organizador=organizador,
        publicado=publicado,
    )


def criar_conta(email):
    return get_user_model().objects.create_user(
        nome='Pessoa', sobrenome='Teste', nome_usuario=email.split('@')[0],
        email=email, password='senha-segura-123',
    )


def _organizador(email):
    conta = criar_conta(email)
    conta.organizador = True
    conta.save()
    return conta


# Rotas usadas nos testes. As páginas de contas e pedidos são da outra parte da
# equipe; aqui elas viram páginas provisórias, para o menu (navbar.html) funcionar
# mesmo antes dessas rotas existirem.
def _provisoria(request, **kwargs):
    return HttpResponse('Página provisória')


urlpatterns = [
    path('carrinho/', include('carrinho.urls')),
    path('contas/login/', _provisoria, name='login_usuario'),
    path('contas/logout/', _provisoria, name='logout_usuario'),
    path('contas/registrar/', _provisoria, name='registrar'),
    path('pedidos/finalizar/', _provisoria, name='finalizar_compra'),
    path('pedidos/confirmar/', _provisoria, name='confirmar_pagamento'),
    path('pedidos/meus-ingressos/', _provisoria, name='meus_ingressos'),
    path('', include('eventos.urls')),
]
ROTAS_TESTE = 'eventos.tests'


# Testes de exemplo das regras principais (o CI roda todos a cada push).
@override_settings(ROOT_URLCONF=ROTAS_TESTE)
class PaginaInicialTests(TestCase):
    def test_home_mostra_so_publicados_e_futuros(self):
        criar_evento(titulo='Publicado', publicado=True)
        criar_evento(titulo='Rascunho')
        criar_evento(titulo='Passado', dias=-1, publicado=True)
        resposta = self.client.get('/')
        self.assertContains(resposta, 'Publicado')
        self.assertNotContains(resposta, 'Rascunho')
        self.assertNotContains(resposta, 'Passado')


@override_settings(ROOT_URLCONF=ROTAS_TESTE)
class AreaOrganizadorTests(TestCase):
    def setUp(self):
        self.organizador = _organizador('dono@exemplo.com')
        self.client.force_login(self.organizador)

    def test_publicar_exige_lote(self):
        evento = criar_evento(organizador=self.organizador)
        self.client.post(f'/eventos/{evento.id}/publicar/')
        evento.refresh_from_db()
        self.assertFalse(evento.publicado)
        self.client.post(f'/eventos/{evento.id}/lotes/novo/', {'nome': 'Inteira', 'preco': '10', 'quantidade': '5'})
        self.client.post(f'/eventos/{evento.id}/publicar/')
        evento.refresh_from_db()
        self.assertTrue(evento.publicado)

    def test_nao_mexe_em_evento_de_outro_organizador(self):
        evento = criar_evento(organizador=_organizador('outro@exemplo.com'))
        self.assertEqual(self.client.get(f'/eventos/{evento.id}/editar/').status_code, 404)
        self.assertEqual(self.client.get(f'/eventos/{evento.id}/participantes/').status_code, 404)
        self.assertEqual(self.client.post(f'/eventos/{evento.id}/excluir/').status_code, 404)
