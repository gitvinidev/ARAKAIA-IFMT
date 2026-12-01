from django.db import models

from eventos.models import Lote


class Carrinho(models.Model):
    """Carrinho ligado à sessão do navegador (carrinho_id = chave da sessão)."""

    carrinho_id = models.CharField(max_length=250, blank=True)
    data_criacao = models.DateField(auto_now_add=True)

    class Meta:
        verbose_name = 'carrinho'
        verbose_name_plural = 'carrinhos'

    def __str__(self):
        return self.carrinho_id


class ItemCarrinho(models.Model):
    """Um lote dentro do carrinho, com a quantidade escolhida."""

    lote = models.ForeignKey(Lote, on_delete=models.CASCADE)
    carrinho = models.ForeignKey(Carrinho, on_delete=models.CASCADE)
    quantidade = models.IntegerField()
    ativo = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'item do carrinho'
        verbose_name_plural = 'itens do carrinho'

    def subtotal(self):
        return self.lote.preco * self.quantidade

    def __str__(self):
        return f'{self.lote} x {self.quantidade}'
