from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import number_format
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
    # marcado pelo administrador para aparecer no topo da página inicial
    destaque = models.BooleanField(
        'em destaque', default=False,
        help_text='Mostrado no topo da página inicial. Escolhido pelo administrador.',
    )
    categoria = models.ForeignKey(Categoria, on_delete=models.CASCADE)
    organizador = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    class Meta:
        verbose_name = 'evento'
        verbose_name_plural = 'eventos'
        ordering = ['data']

    def save(self, *args, **kwargs):
        # O EventoForm não tem o campo slug: ele é gerado a partir do título.
        # Se já existir um evento com o mesmo slug, acrescenta -2, -3...
        # "meus" e "novo" ficam de fora porque já são endereços da área do organizador.
        if not self.slug:
            base = slugify(self.titulo)[:190] or 'evento'
            slug = base
            numero = 2
            while slug in ('meus', 'novo') or Evento.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f'{base}-{numero}'
                numero += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_url(self):
        """Endereço da página de detalhes do evento."""
        return reverse('detalhe_evento', args=[self.slug])

    def encerrado(self):
        """Evento cuja data já passou: sai das listas e para de vender."""
        return self.data < timezone.now()

    def texto_preco(self):
        """Resumo do preço mostrado nos cartões e no destaque da página inicial."""
        lotes = self.lote_set.all()
        if not lotes:
            return ''
        # preços dos lotes que estão à venda agora
        precos = [lote.preco for lote in lotes if lote.liberado() and not lote.esgotado()]
        if not precos:
            return 'Esgotado'
        if max(precos) == 0:
            return 'Gratuito'
        if min(precos) == 0:
            return 'Tem ingresso gratuito'
        texto = f'R$ {number_format(min(precos), 2)}'
        return f'A partir de {texto}' if len(set(precos)) > 1 else texto

    def __str__(self):
        return self.titulo


class Lote(models.Model):
    """Grupo de ingressos de um evento com o mesmo nome, preço e quantidade."""

    nome = models.CharField(max_length=100)
    preco = models.DecimalField(max_digits=10, decimal_places=2)
    quantidade = models.PositiveIntegerField()
    # virada automática: o lote só é liberado quando o anterior esgotar
    apos_anterior = models.BooleanField('liberar só quando o lote anterior esgotar', default=False)
    evento = models.ForeignKey(Evento, on_delete=models.CASCADE)

    class Meta:
        verbose_name = 'lote'
        verbose_name_plural = 'lotes'
        ordering = ['preco']

    def esgotado(self):
        return self.quantidade == 0

    def lote_anterior(self):
        """O lote cadastrado imediatamente antes deste, no mesmo evento."""
        return Lote.objects.filter(evento=self.evento, id__lt=self.id).order_by('-id').first()

    def liberado(self):
        """Lote sem virada está sempre liberado; com virada, só depois que o anterior esgota."""
        if not self.apos_anterior:
            return True
        anterior = self.lote_anterior()
        return anterior is None or anterior.esgotado()

    def __str__(self):
        return f'{self.evento} - {self.nome}'
