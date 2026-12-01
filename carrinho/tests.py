from decimal import Decimal

from django.test import TestCase

from eventos.models import Lote
from eventos.tests import criar_evento

from .models import Carrinho, ItemCarrinho


class ItemCarrinhoTests(TestCase):
    def test_subtotal_e_preco_vezes_quantidade(self):
        lote = Lote.objects.create(nome='2º lote', preco=Decimal('40.00'), quantidade=10, evento=criar_evento())
        carrinho = Carrinho.objects.create(carrinho_id='sessao-teste')
        item = ItemCarrinho.objects.create(lote=lote, carrinho=carrinho, quantidade=3)
        self.assertEqual(item.subtotal(), Decimal('120.00'))
