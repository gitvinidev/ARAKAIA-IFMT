import uuid
from io import BytesIO

import qrcode
from django.conf import settings
from django.core.files.base import ContentFile
from django.db import models

from eventos.models import Lote


class Pedido(models.Model):
    """Compra feita por um participante."""

    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    data = models.DateTimeField(auto_now_add=True)
    total = models.DecimalField(max_digits=10, decimal_places=2)
    pago = models.BooleanField(default=False)

    class Meta:
        verbose_name = 'pedido'
        verbose_name_plural = 'pedidos'
        ordering = ['-data']

    def __str__(self):
        return f'Pedido {self.id}'


class Ingresso(models.Model):
    """Ingresso individual, com código único e QR code."""

    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE)
    # PROTECT: não deixa apagar um lote (nem o evento dele) que já tenha ingresso vendido
    lote = models.ForeignKey(Lote, on_delete=models.PROTECT)
    codigo = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    qrcode = models.ImageField(upload_to='qrcodes', blank=True)
    data_emissao = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'ingresso'
        verbose_name_plural = 'ingressos'

    def gerar_qrcode(self):
        """Gera a imagem do QR code com o código do ingresso e guarda no campo qrcode."""
        imagem = qrcode.make(str(self.codigo))
        buffer = BytesIO()
        imagem.save(buffer, format='PNG')
        self.qrcode.save(f'{self.codigo}.png', ContentFile(buffer.getvalue()), save=False)

    def save(self, *args, **kwargs):
        if not self.qrcode:
            self.gerar_qrcode()
        super().save(*args, **kwargs)

    def __str__(self):
        return str(self.codigo)
