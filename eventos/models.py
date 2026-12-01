from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.text import slugify

from categorias.models import Categoria


class Evento(models.Model):
    """Evento cadastrado por um organizador."""

    titulo = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    descricao = models.TextField()
    imagem = models.ImageField(upload_to='fotos/eventos', blank=True)
    data = models.DateTimeField()
    local = models.CharField(max_length=200)
    cidade = models.CharField(max_length=100)
    publicado = models.BooleanField(default=False)
    categoria = models.ForeignKey(Categoria, on_delete=models.CASCADE)
    organizador = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    class Meta:
        verbose_name = 'evento'
        verbose_name_plural = 'eventos'
        ordering = ['data']

    def save(self, *args, **kwargs):
        # O EventoForm não tem o campo slug: ele é gerado a partir do título.
        # Se já existir um evento com o mesmo slug, acrescenta -2, -3...
        if not self.slug:
            base = slugify(self.titulo)
            slug = base
            numero = 2
            while Evento.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f'{base}-{numero}'
                numero += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_url(self):
        """Endereço da página de detalhes do evento."""
        return reverse('detalhe_evento', args=[self.slug])

    def __str__(self):
        return self.titulo


class Lote(models.Model):
    """Grupo de ingressos de um evento com o mesmo nome, preço e quantidade."""

    nome = models.CharField(max_length=100)
    preco = models.DecimalField(max_digits=10, decimal_places=2)
    quantidade = models.PositiveIntegerField()
    evento = models.ForeignKey(Evento, on_delete=models.CASCADE)

    class Meta:
        verbose_name = 'lote'
        verbose_name_plural = 'lotes'

    def esgotado(self):
        return self.quantidade == 0

    def __str__(self):
        return f'{self.evento} - {self.nome}'
