import shutil
import tempfile
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.http import HttpResponse
from django.test import TestCase, override_settings
from django.urls import include, path
from django.utils import timezone

from categorias.models import Categoria

from .models import Evento, Lote

MEDIA_TESTE = tempfile.mkdtemp()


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


class EventoTests(TestCase):
    def test_slug_gerado_a_partir_do_titulo(self):
        self.assertEqual(criar_evento().slug, 'noite-de-rasqueado')

    def test_slug_repetido_ganha_numero(self):
        criar_evento()
        self.assertEqual(criar_evento().slug, 'noite-de-rasqueado-2')

    def test_slug_nao_usa_enderecos_do_organizador(self):
        self.assertEqual(criar_evento(titulo='Novo').slug, 'novo-2')

    def test_encerrado_depois_da_data(self):
        self.assertTrue(criar_evento(dias=-1).encerrado())
        self.assertFalse(criar_evento(titulo='Futuro').encerrado())

    def test_texto_preco(self):
        evento = criar_evento()
        self.assertEqual(evento.texto_preco(), '')
        Lote.objects.create(nome='Meia', preco=Decimal('20.00'), quantidade=5, evento=evento)
        Lote.objects.create(nome='Inteira', preco=Decimal('40.00'), quantidade=5, evento=evento)
        self.assertEqual(evento.texto_preco(), 'A partir de R$ 20,00')
        Lote.objects.filter(evento=evento).update(quantidade=0)
        self.assertEqual(evento.texto_preco(), 'Esgotado')


class LoteTests(TestCase):
    def test_esgotado_quando_quantidade_e_zero(self):
        evento = criar_evento()
        self.assertTrue(Lote(nome='1º lote', preco=30, quantidade=0, evento=evento).esgotado())
        self.assertFalse(Lote(nome='2º lote', preco=40, quantidade=5, evento=evento).esgotado())

    def test_virada_de_lote(self):
        evento = criar_evento()
        primeiro = Lote.objects.create(nome='1º lote', preco=30, quantidade=2, evento=evento)
        segundo = Lote.objects.create(nome='2º lote', preco=40, quantidade=5, evento=evento, apos_anterior=True)
        self.assertTrue(primeiro.liberado())
        self.assertFalse(segundo.liberado())
        primeiro.quantidade = 0
        primeiro.save()
        self.assertTrue(segundo.liberado())


@override_settings(ROOT_URLCONF=ROTAS_TESTE)
class PaginasPublicasTests(TestCase):
    def test_home_mostra_so_publicados_e_futuros(self):
        criar_evento(titulo='Publicado', publicado=True)
        criar_evento(titulo='Rascunho')
        criar_evento(titulo='Passado', dias=-1, publicado=True)
        resposta = self.client.get('/')
        self.assertContains(resposta, 'Publicado')
        self.assertNotContains(resposta, 'Rascunho')
        self.assertNotContains(resposta, 'Passado')

    def test_destaque_escolhido_pelo_admin(self):
        criar_evento(titulo='Próximo', dias=1, publicado=True)
        escolhido = criar_evento(titulo='Escolhido', dias=20, publicado=True)
        escolhido.destaque = True
        escolhido.save()
        self.assertEqual(self.client.get('/').context['destaque'], escolhido)

    def test_filtro_por_categoria(self):
        criar_evento(titulo='Show', publicado=True)
        outra = Categoria.objects.create(nome='Teatro', slug='teatro')
        resposta = self.client.get(outra.get_url())
        self.assertEqual(resposta.context['quantidade'], 0)
        self.assertEqual(self.client.get('/categoria/inexistente/').status_code, 404)

    def test_detalhe_so_de_evento_publicado(self):
        publicado = criar_evento(titulo='Aberto', publicado=True)
        rascunho = criar_evento(titulo='Fechado')
        self.assertEqual(self.client.get(publicado.get_url()).status_code, 200)
        self.assertEqual(self.client.get(rascunho.get_url()).status_code, 404)


@override_settings(ROOT_URLCONF=ROTAS_TESTE)
class AreaOrganizadorTests(TestCase):
    def setUp(self):
        self.organizador = _organizador('dono@exemplo.com')
        self.client.force_login(self.organizador)
        self.categoria = Categoria.objects.create(nome='Shows', slug='shows')

    def test_exige_login(self):
        self.client.logout()
        resposta = self.client.get('/eventos/meus/')
        self.assertRedirects(resposta, '/contas/login/?next=/eventos/meus/', fetch_redirect_response=False)

    def test_paginas_do_organizador_abrem(self):
        evento = criar_evento(organizador=self.organizador)
        lote = Lote.objects.create(nome='Inteira', preco=10, quantidade=5, evento=evento)
        for url in ['/eventos/meus/', '/eventos/novo/', f'/eventos/{evento.id}/painel/',
                    f'/eventos/{evento.id}/editar/', f'/eventos/{evento.id}/excluir/',
                    f'/eventos/{evento.id}/lotes/novo/', f'/eventos/lotes/{lote.id}/editar/',
                    f'/eventos/lotes/{lote.id}/excluir/', f'/eventos/{evento.id}/participantes/']:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_participante_nao_cria_evento(self):
        self.client.force_login(criar_conta('participante@exemplo.com'))
        self.assertRedirects(self.client.get('/eventos/novo/'), '/', fetch_redirect_response=False)

    def test_cria_evento_como_rascunho(self):
        data = (timezone.localtime() + timedelta(days=5)).strftime('%Y-%m-%dT%H:%M')
        resposta = self.client.post('/eventos/novo/', {
            'titulo': 'Sarau', 'descricao': 'd', 'categoria': self.categoria.id,
            'data': data, 'local': 'Praça', 'cidade': 'Cuiabá',
        })
        evento = Evento.objects.get(titulo='Sarau')
        self.assertRedirects(resposta, f'/eventos/{evento.id}/painel/', fetch_redirect_response=False)
        self.assertFalse(evento.publicado)
        self.assertEqual(evento.organizador, self.organizador)

    def test_nao_aceita_data_no_passado(self):
        data = (timezone.localtime() - timedelta(days=1)).strftime('%Y-%m-%dT%H:%M')
        resposta = self.client.post('/eventos/novo/', {
            'titulo': 'Antigo', 'descricao': 'd', 'categoria': self.categoria.id,
            'data': data, 'local': 'Praça', 'cidade': 'Cuiabá',
        })
        self.assertEqual(resposta.status_code, 200)
        self.assertFalse(Evento.objects.filter(titulo='Antigo').exists())

    def test_publicar_exige_lote(self):
        evento = criar_evento(organizador=self.organizador)
        self.client.post(f'/eventos/{evento.id}/publicar/')
        evento.refresh_from_db()
        self.assertFalse(evento.publicado)
        self.client.post(f'/eventos/{evento.id}/lotes/novo/', {'nome': 'Inteira', 'preco': '10', 'quantidade': '5'})
        self.client.post(f'/eventos/{evento.id}/publicar/')
        evento.refresh_from_db()
        self.assertTrue(evento.publicado)

    def test_lote_com_preco_negativo_nao_salva(self):
        evento = criar_evento(organizador=self.organizador)
        self.client.post(f'/eventos/{evento.id}/lotes/novo/', {'nome': 'X', 'preco': '-1', 'quantidade': '5'})
        self.assertFalse(Lote.objects.filter(evento=evento).exists())

    def test_nao_mexe_em_evento_de_outro_organizador(self):
        evento = criar_evento(organizador=_organizador('outro@exemplo.com'))
        self.assertEqual(self.client.get(f'/eventos/{evento.id}/editar/').status_code, 404)
        self.assertEqual(self.client.get(f'/eventos/{evento.id}/participantes/').status_code, 404)
        self.assertEqual(self.client.post(f'/eventos/{evento.id}/excluir/').status_code, 404)


@override_settings(ROOT_URLCONF=ROTAS_TESTE, MEDIA_ROOT=MEDIA_TESTE)
class ParticipantesEExclusaoTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_TESTE, ignore_errors=True)

    def setUp(self):
        from pedidos.models import Ingresso, Pedido
        self.organizador = _organizador('dono@exemplo.com')
        self.client.force_login(self.organizador)
        self.evento = criar_evento(organizador=self.organizador, publicado=True)
        self.lote = Lote.objects.create(nome='Inteira', preco=10, quantidade=5, evento=self.evento)
        self.comprador = criar_conta('ana@exemplo.com')
        pedido = Pedido.objects.create(usuario=self.comprador, total=10, pago=True)
        self.ingresso = Ingresso.objects.create(pedido=pedido, lote=self.lote)

    def test_lista_e_busca_participantes(self):
        url = f'/eventos/{self.evento.id}/participantes/'
        self.assertContains(self.client.get(url), 'ana@exemplo.com')
        self.assertEqual(len(self.client.get(url, {'busca': 'ana@'}).context['ingressos']), 1)
        self.assertEqual(len(self.client.get(url, {'busca': 'ninguem'}).context['ingressos']), 0)

    def test_nao_exclui_evento_nem_lote_com_ingresso_vendido(self):
        self.client.post(f'/eventos/{self.evento.id}/excluir/')
        self.client.post(f'/eventos/lotes/{self.lote.id}/excluir/')
        self.assertTrue(Evento.objects.filter(id=self.evento.id).exists())
        self.assertTrue(Lote.objects.filter(id=self.lote.id).exists())
