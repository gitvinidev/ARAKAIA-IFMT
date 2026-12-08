import shutil
import tempfile
from datetime import timedelta
from decimal import Decimal
from unittest import mock

from django.contrib.messages import get_messages
from django.db.models import ProtectedError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from carrinho.models import ItemCarrinho
from categorias.models import Categoria
from contas.models import Conta
from eventos.models import Evento, Lote
from eventos.tests import criar_evento

from .models import Ingresso, Pedido

MEDIA_TESTE = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA_TESTE)
class IngressoTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_TESTE, ignore_errors=True)

    def setUp(self):
        evento = criar_evento()
        self.lote = Lote.objects.create(nome='Inteira', preco=Decimal('40.00'), quantidade=10, evento=evento)
        self.pedido = Pedido.objects.create(usuario=evento.organizador, total=Decimal('40.00'), pago=True)

    def test_ingresso_ganha_codigo_unico_e_qrcode(self):
        primeiro = Ingresso.objects.create(pedido=self.pedido, lote=self.lote)
        segundo = Ingresso.objects.create(pedido=self.pedido, lote=self.lote)
        self.assertNotEqual(primeiro.codigo, segundo.codigo)
        self.assertTrue(primeiro.qrcode.name.endswith(f'{primeiro.codigo}.png'))

    def test_nao_apaga_lote_com_ingresso_vendido(self):
        Ingresso.objects.create(pedido=self.pedido, lote=self.lote)
        with self.assertRaises(ProtectedError):
            self.lote.delete()


@override_settings(MEDIA_ROOT=MEDIA_TESTE)
class PedidoTestCase(TestCase):
    """Base: um organizador, três compradores, um evento futuro e um lote de 5 ingressos."""

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_TESTE, ignore_errors=True)

    def setUp(self):
        self.organizador = self._conta('org')
        self.ana = self._conta('ana')
        self.bruno = self._conta('bruno')

        categoria = Categoria.objects.create(nome='Shows', slug='shows')
        self.evento = Evento.objects.create(
            titulo='Show de teste', slug='show-de-teste', descricao='Descrição',
            data=timezone.now() + timedelta(days=30), local='Teatro', cidade='Cuiabá',
            publicado=True, categoria=categoria, organizador=self.organizador,
        )
        self.lote = Lote.objects.create(nome='1º lote', preco=Decimal('40.00'), quantidade=5, evento=self.evento)

    def _conta(self, apelido):
        return Conta.objects.create_user(
            nome=apelido.capitalize(), sobrenome='Teste', nome_usuario=apelido,
            email=f'{apelido}@exemplo.com', password='senha-segura-123',
        )

    def _entrar_e_encher_carrinho(self, conta, quantidade, lote=None):
        """Entra com a conta e coloca 'quantidade' ingressos do lote no carrinho."""
        lote = lote or self.lote
        self.client.force_login(conta)
        for _ in range(quantidade):
            self.client.post(reverse('adicionar_carrinho', args=[lote.id]))

    def _comprar(self, conta, quantidade):
        """Faz a compra inteira e devolve o pedido criado."""
        self._entrar_e_encher_carrinho(conta, quantidade)
        resposta = self.client.post(reverse('confirmar_pagamento'))
        self.assertEqual(resposta.status_code, 302)
        return Pedido.objects.get(usuario=conta)

    def _mensagens(self, resposta):
        return [str(m) for m in get_messages(resposta.wsgi_request)]


class AcessoTests(PedidoTestCase):
    def test_paginas_de_pedidos_sem_login_redirecionam_para_o_login(self):
        paginas = [
            ('get', reverse('finalizar_compra')),
            ('get', reverse('confirmacao', args=[1])),
            ('get', reverse('meus_ingressos')),
            ('post', reverse('confirmar_pagamento')),
            ('post', reverse('cancelar_pedido', args=[1])),
        ]
        for metodo, url in paginas:
            with self.subTest(url=url):
                resposta = getattr(self.client, metodo)(url)
                self.assertRedirects(resposta, f'{reverse("login_usuario")}?next={url}', fetch_redirect_response=False)

    def test_confirmar_e_cancelar_nao_aceitam_get(self):
        self.client.force_login(self.ana)
        self.assertEqual(self.client.get(reverse('confirmar_pagamento')).status_code, 405)
        self.assertEqual(self.client.get(reverse('cancelar_pedido', args=[1])).status_code, 405)


class ConfirmarPagamentoTests(PedidoTestCase):
    def test_cria_pedido_ingressos_baixa_estoque_e_esvazia_carrinho(self):
        pedido = self._comprar(self.ana, 2)

        self.assertEqual(pedido.total, Decimal('80.00'))
        self.assertTrue(pedido.pago)
        self.assertEqual(pedido.ingresso_set.count(), 2)
        self.lote.refresh_from_db()
        self.assertEqual(self.lote.quantidade, 3)
        self.assertFalse(ItemCarrinho.objects.exists())

    def test_redireciona_para_a_confirmacao_do_pedido(self):
        self._entrar_e_encher_carrinho(self.ana, 1)
        resposta = self.client.post(reverse('confirmar_pagamento'))
        pedido = Pedido.objects.get()
        self.assertRedirects(resposta, reverse('confirmacao', args=[pedido.id]))

    def test_sem_quantidade_suficiente_nao_cria_nada(self):
        self._entrar_e_encher_carrinho(self.ana, 2)
        # enquanto o carrinho esperava, outra pessoa comprou: sobrou só 1 ingresso
        Lote.objects.filter(id=self.lote.id).update(quantidade=1)

        resposta = self.client.post(reverse('confirmar_pagamento'))

        self.assertRedirects(resposta, reverse('finalizar_compra'), fetch_redirect_response=False)
        self.assertFalse(Pedido.objects.exists())
        self.assertFalse(Ingresso.objects.exists())
        self.lote.refresh_from_db()
        self.assertEqual(self.lote.quantidade, 1)
        self.assertTrue(ItemCarrinho.objects.exists())
        self.assertTrue(any('só 1 ingresso' in m for m in self._mensagens(resposta)))

    def test_evento_que_ja_passou_nao_vende(self):
        self._entrar_e_encher_carrinho(self.ana, 1)
        Evento.objects.filter(id=self.evento.id).update(data=timezone.now() - timedelta(days=1))

        resposta = self.client.post(reverse('confirmar_pagamento'))

        self.assertRedirects(resposta, reverse('finalizar_compra'), fetch_redirect_response=False)
        self.assertFalse(Pedido.objects.exists())
        self.assertTrue(any('não está mais à venda' in m for m in self._mensagens(resposta)))

    def test_evento_despublicado_nao_vende(self):
        self._entrar_e_encher_carrinho(self.ana, 1)
        Evento.objects.filter(id=self.evento.id).update(publicado=False)

        self.client.post(reverse('confirmar_pagamento'))

        self.assertFalse(Pedido.objects.exists())

    def test_lote_da_virada_ainda_fechado_nao_vende(self):
        lote2 = Lote.objects.create(nome='2º lote', preco=Decimal('60.00'), quantidade=5, evento=self.evento, apos_anterior=True)
        self.client.force_login(self.ana)
        # entra no carrinho direto pelo model: pela tela, o carrinho já recusaria o lote fechado
        self.client.post(reverse('adicionar_carrinho', args=[self.lote.id]))
        item = ItemCarrinho.objects.get()
        ItemCarrinho.objects.create(lote=lote2, carrinho=item.carrinho, quantidade=1)

        resposta = self.client.post(reverse('confirmar_pagamento'))

        self.assertFalse(Pedido.objects.exists())
        self.assertTrue(any('ainda não está à venda' in m for m in self._mensagens(resposta)))

    def test_carrinho_vazio_volta_para_o_carrinho(self):
        self.client.force_login(self.ana)
        resposta = self.client.post(reverse('confirmar_pagamento'))
        self.assertRedirects(resposta, reverse('ver_carrinho'), fetch_redirect_response=False)
        self.assertFalse(Pedido.objects.exists())

    def test_falha_no_meio_desfaz_tudo(self):
        self._entrar_e_encher_carrinho(self.ana, 2)

        # o 1º ingresso é emitido; o 2º falha ao gerar o QR code (ex.: disco cheio)
        with mock.patch.object(Ingresso, 'gerar_qrcode', side_effect=[None, OSError('disco cheio')]):
            with self.assertRaises(OSError):
                self.client.post(reverse('confirmar_pagamento'))

        self.assertFalse(Pedido.objects.exists())
        self.assertFalse(Ingresso.objects.exists())
        self.lote.refresh_from_db()
        self.assertEqual(self.lote.quantidade, 5)
        self.assertTrue(ItemCarrinho.objects.exists())


class VisualizarPedidosTests(PedidoTestCase):
    def test_usuario_nao_ve_a_confirmacao_de_outro(self):
        pedido = self._comprar(self.ana, 1)
        self.client.logout()
        self.client.force_login(self.bruno)

        resposta = self.client.get(reverse('confirmacao', args=[pedido.id]))

        self.assertEqual(resposta.status_code, 404)

    def test_dono_ve_a_confirmacao(self):
        pedido = self._comprar(self.ana, 2)
        resposta = self.client.get(reverse('confirmacao', args=[pedido.id]))
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(len(resposta.context['ingressos']), 2)

    def test_meus_ingressos_mostra_so_os_do_proprio_usuario(self):
        self._comprar(self.ana, 2)
        self.client.logout()
        self.client.force_login(self.bruno)

        resposta = self.client.get(reverse('meus_ingressos'))

        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.context['total'], 0)

    def test_meus_ingressos_separa_proximos_e_ja_realizados(self):
        self._comprar(self.ana, 1)
        Evento.objects.filter(id=self.evento.id).update(data=timezone.now() - timedelta(days=1))

        resposta = self.client.get(reverse('meus_ingressos'))

        self.assertEqual(len(resposta.context['proximos']), 0)
        self.assertEqual(len(resposta.context['passados']), 1)


class CancelarPedidoTests(PedidoTestCase):
    def test_cancelar_devolve_a_quantidade_ao_lote_e_pede_reembolso(self):
        pedido = self._comprar(self.ana, 2)
        self.lote.refresh_from_db()
        self.assertEqual(self.lote.quantidade, 3)

        resposta = self.client.post(reverse('cancelar_pedido', args=[pedido.id]))

        self.assertRedirects(resposta, reverse('meus_ingressos'), fetch_redirect_response=False)
        pedido.refresh_from_db()
        self.assertTrue(pedido.cancelado)
        self.assertIsNotNone(pedido.data_cancelamento)
        self.assertEqual(pedido.reembolso, 'solicitado')
        self.lote.refresh_from_db()
        self.assertEqual(self.lote.quantidade, 5)
        # os ingressos continuam no banco, para o histórico
        self.assertEqual(pedido.ingresso_set.count(), 2)

    def test_cancelar_duas_vezes_nao_devolve_estoque_em_dobro(self):
        pedido = self._comprar(self.ana, 2)
        self.client.post(reverse('cancelar_pedido', args=[pedido.id]))

        resposta = self.client.post(reverse('cancelar_pedido', args=[pedido.id]))

        self.lote.refresh_from_db()
        self.assertEqual(self.lote.quantidade, 5)
        self.assertTrue(any('não pode mais ser cancelado' in m for m in self._mensagens(resposta)))

    def test_nao_cancela_pedido_de_evento_que_ja_passou(self):
        pedido = self._comprar(self.ana, 1)
        Evento.objects.filter(id=self.evento.id).update(data=timezone.now() - timedelta(days=1))

        resposta = self.client.post(reverse('cancelar_pedido', args=[pedido.id]))

        pedido.refresh_from_db()
        self.assertFalse(pedido.cancelado)
        self.lote.refresh_from_db()
        self.assertEqual(self.lote.quantidade, 4)
        self.assertTrue(any('não pode mais ser cancelado' in m for m in self._mensagens(resposta)))

    def test_nao_cancela_pedido_de_outro_usuario(self):
        pedido = self._comprar(self.ana, 1)
        self.client.logout()
        self.client.force_login(self.bruno)

        resposta = self.client.post(reverse('cancelar_pedido', args=[pedido.id]))

        self.assertEqual(resposta.status_code, 404)
        pedido.refresh_from_db()
        self.assertFalse(pedido.cancelado)

    def test_pedido_gratuito_nao_gera_reembolso(self):
        self.lote.preco = Decimal('0.00')
        self.lote.save()
        pedido = self._comprar(self.ana, 1)

        self.client.post(reverse('cancelar_pedido', args=[pedido.id]))

        pedido.refresh_from_db()
        self.assertTrue(pedido.cancelado)
        self.assertEqual(pedido.reembolso, '')

    def test_ingressos_cancelados_aparecem_em_meus_ingressos_sem_qr_code(self):
        pedido = self._comprar(self.ana, 1)
        self.client.post(reverse('cancelar_pedido', args=[pedido.id]))

        resposta = self.client.get(reverse('meus_ingressos'))

        self.assertEqual(len(resposta.context['proximos']), 0)
        self.assertEqual(len(resposta.context['cancelados']), 1)
        self.assertContains(resposta, 'Cancelado')
        ingresso = Ingresso.objects.get()
        self.assertNotContains(resposta, f'id="qr-{ingresso.id}"')

    def test_botao_de_cancelar_so_aparece_quando_pode_cancelar(self):
        pedido = self._comprar(self.ana, 1)
        url = reverse('cancelar_pedido', args=[pedido.id])
        self.assertContains(self.client.get(reverse('meus_ingressos')), url)

        self.client.post(url)

        self.assertNotContains(self.client.get(reverse('meus_ingressos')), url)


class AdminReembolsoTests(PedidoTestCase):
    def test_acao_marca_o_reembolso_como_feito(self):
        pedido = self._comprar(self.ana, 1)
        self.client.post(reverse('cancelar_pedido', args=[pedido.id]))
        admin = Conta.objects.create_superuser(
            nome='Admin', sobrenome='Arakaia', nome_usuario='admin',
            email='admin@exemplo.com', password='senha-segura-123',
        )
        self.client.force_login(admin)

        self.client.post(reverse('admin:pedidos_pedido_changelist'), {
            'action': 'marcar_reembolso_feito',
            'index': 0,
            '_selected_action': [pedido.id],
        })

        pedido.refresh_from_db()
        self.assertEqual(pedido.reembolso, 'reembolsado')
