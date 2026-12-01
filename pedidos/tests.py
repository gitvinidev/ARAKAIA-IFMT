import shutil
import tempfile
from decimal import Decimal

from django.db.models import ProtectedError
from django.test import TestCase, override_settings

from eventos.models import Lote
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
