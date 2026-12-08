"""Rotas do projeto Arakaia."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('contas/', include('contas.urls')),
    path('carrinho/', include('carrinho.urls')),
    path('pedidos/', include('pedidos.urls')),
    path('', include('eventos.urls')),
]

# Em desenvolvimento, o próprio Django serve as imagens enviadas (pasta media)
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
