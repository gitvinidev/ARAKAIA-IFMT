from decimal import Decimal

from django.contrib import auth
from django.contrib.sessions.backends.db import SessionStore
from django.test import RequestFactory, TestCase, override_settings

from eventos.models import Lote
from eventos.tests import ROTAS_TESTE, criar_conta, criar_evento

from .models import Carrinho, ItemCarrinho
from .views import _carrinho_id


class ItemCarrinhoTests(TestCase):
    def test_subtotal_e_preco_vezes_quantidade(self):
        lote = Lote.objects.create(nome='2º lote', preco=Decimal('40.00'), quantidade=10, evento=criar_evento())
        carrinho = Carrinho.objects.create(carrinho_id='sessao-teste')
        item = ItemCarrinho.objects.create(lote=lote, carrinho=carrinho, quantidade=3)
        self.assertEqual(item.subtotal(), Decimal('120.00'))


@override_settings(ROOT_URLCONF=ROTAS_TESTE)
class CarrinhoViewsTests(TestCase):
    def setUp(self):
        self.evento = criar_evento(publicado=True)
        self.lote = Lote.objects.create(nome='Inteira', preco=Decimal('25.00'), quantidade=2, evento=self.evento)

    def adicionar(self, lote=None):
        return self.client.post(f'/carrinho/adicionar/{(lote or self.lote).id}/')

    def test_adiciona_sem_login_e_soma_o_total(self):
        self.assertRedirects(self.adicionar(), '/carrinho/', fetch_redirect_response=False)
        self.adicionar()
        resposta = self.client.get('/carrinho/')
        self.assertEqual(resposta.context['total'], Decimal('50.00'))
        self.assertEqual(resposta.context['contador_carrinho'], 2)

    def test_nao_passa_da_quantidade_do_lote(self):
        for _ in range(3):
            self.adicionar()
        self.assertEqual(ItemCarrinho.objects.get().quantidade, 2)

    def test_diminuir_e_remover(self):
        self.adicionar()
        self.adicionar()
        self.client.post(f'/carrinho/diminuir/{self.lote.id}/')
        self.assertEqual(ItemCarrinho.objects.get().quantidade, 1)
        self.client.post(f'/carrinho/remover/{self.lote.id}/')
        self.assertFalse(ItemCarrinho.objects.exists())

    def test_lote_da_virada_so_entra_depois_do_anterior_esgotar(self):
        segundo = Lote.objects.create(nome='2º lote', preco=30, quantidade=5, evento=self.evento, apos_anterior=True)
        self.adicionar(segundo)
        self.assertFalse(ItemCarrinho.objects.exists())

    def test_evento_encerrado_nao_vende(self):
        passado = criar_evento(titulo='Já foi', dias=-1, publicado=True)
        lote = Lote.objects.create(nome='Inteira', preco=10, quantidade=5, evento=passado)
        self.adicionar(lote)
        self.assertFalse(ItemCarrinho.objects.exists())

    def test_evento_nao_publicado_da_404(self):
        rascunho = criar_evento(titulo='Rascunho')
        lote = Lote.objects.create(nome='Inteira', preco=10, quantidade=5, evento=rascunho)
        self.assertEqual(self.adicionar(lote).status_code, 404)


class CarrinhoDepoisDoLoginTests(TestCase):
    def test_login_troca_a_sessao_mas_mantem_o_carrinho(self):
        request = RequestFactory().get('/')
        request.session = SessionStore()
        antes = _carrinho_id(request)
        chave_antes = request.session.session_key
        auth.login(request, criar_conta('ana@exemplo.com'))
        self.assertNotEqual(request.session.session_key, chave_antes)
        self.assertEqual(_carrinho_id(request), antes)
