from django.test import TestCase, override_settings

from eventos.tests import ROTAS_TESTE

from .models import Categoria


@override_settings(ROOT_URLCONF=ROTAS_TESTE)
class MenuCategoriasTests(TestCase):
    def test_menu_mostra_as_categorias_em_ordem(self):
        Categoria.objects.create(nome='Teatro', slug='teatro')
        Categoria.objects.create(nome='Sarau', slug='sarau')
        resposta = self.client.get('/')
        self.assertEqual([c.nome for c in resposta.context['menu_categorias']], ['Sarau', 'Teatro'])
        self.assertContains(resposta, '/categoria/sarau/')
