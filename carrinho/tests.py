from decimal import Decimal

from django.test import TestCase, override_settings

from eventos.models import Lote
from eventos.tests import ROTAS_TESTE, criar_evento

from .models import ItemCarrinho


# Testes de exemplo do carrinho (o CI roda todos a cada push).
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
