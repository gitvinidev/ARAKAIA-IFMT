from django.db import models
from django.urls import reverse


class Categoria(models.Model):
    """Categoria de eventos (shows, palestras, oficinas...). Mantida pelo admin."""

    nome = models.CharField(max_length=50, unique=True)
    slug = models.SlugField(max_length=100, unique=True)
    descricao = models.TextField(blank=True)
    imagem = models.ImageField(upload_to='fotos/categorias', blank=True)

    class Meta:
        verbose_name = 'categoria'
        verbose_name_plural = 'categorias'
        ordering = ['nome']

    def get_url(self):
        """Endereço da página inicial filtrada por esta categoria."""
        return reverse('eventos_por_categoria', args=[self.slug])

    def __str__(self):
        return self.nome
