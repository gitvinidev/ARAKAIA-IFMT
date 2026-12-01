from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from categorias.models import Categoria

from .models import Evento, Lote


def criar_evento(titulo='Noite de Rasqueado'):
    organizador, _ = get_user_model().objects.get_or_create(
        email='org@exemplo.com',
        defaults={'nome': 'Org', 'sobrenome': 'Teste', 'nome_usuario': 'org', 'organizador': True},
    )
    categoria, _ = Categoria.objects.get_or_create(nome='Música', slug='musica')
    return Evento.objects.create(
        titulo=titulo, descricao='Descrição', data=timezone.now() + timedelta(days=10),
        local='Casa do Parque', cidade='Cuiabá', categoria=categoria, organizador=organizador,
    )


class EventoTests(TestCase):
    def test_slug_gerado_a_partir_do_titulo(self):
        self.assertEqual(criar_evento().slug, 'noite-de-rasqueado')

    def test_slug_repetido_ganha_numero(self):
        criar_evento()
        self.assertEqual(criar_evento().slug, 'noite-de-rasqueado-2')


class LoteTests(TestCase):
    def test_esgotado_quando_quantidade_e_zero(self):
        evento = criar_evento()
        self.assertTrue(Lote(nome='1º lote', preco=30, quantidade=0, evento=evento).esgotado())
        self.assertFalse(Lote(nome='2º lote', preco=40, quantidade=5, evento=evento).esgotado())
