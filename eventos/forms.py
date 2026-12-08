from django import forms
from django.utils import timezone

from .models import Evento, Lote


class EventoForm(forms.ModelForm):
    """Cadastro e edição do evento (o dono, o slug e a publicação são definidos na view)."""
    # campos do model Evento, rótulos e widgets
    class Meta:
        model = Evento
        fields = ['titulo', 'descricao', 'categoria', 'imagem', 'data', 'local', 'cidade']
        labels = {
            'titulo': 'Título',
            'descricao': 'Descrição',
            'data': 'Data e hora',
        }
        widgets = {
            'descricao': forms.Textarea(attrs={'rows': 4}),
            'data': forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'),
        }

    # aplica as classes do Bootstrap nos campos
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            campo.widget.attrs['class'] = 'form-control'
        self.fields['categoria'].widget.attrs['class'] = 'form-select'

    # não aceita evento com data no passado
    def clean_data(self):
        data = self.cleaned_data['data']
        if data < timezone.now():
            raise forms.ValidationError('A data do evento não pode estar no passado.')
        return data


class LoteForm(forms.ModelForm):
    """Cadastro e edição do lote de ingressos."""
    # campos do model Lote e rótulos
    class Meta:
        model = Lote
        fields = ['nome', 'preco', 'quantidade', 'apos_anterior']
        labels = {
            'preco': 'Preço (R$)',
            'quantidade': 'Quantidade disponível',
        }

    # aplica as classes do Bootstrap; checkbox para a virada
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            campo.widget.attrs['class'] = 'form-control'
        self.fields['apos_anterior'].widget.attrs['class'] = 'form-check-input'

    # valida preço (>= 0) e quantidade (>= 1)
    def clean(self):
        dados = super().clean()
        preco = dados.get('preco')
        quantidade = dados.get('quantidade')
        if preco is not None and preco < 0:
            self.add_error('preco', 'O preço não pode ser negativo.')
        if quantidade is not None and quantidade < 1:
            self.add_error('quantidade', 'A quantidade deve ser de pelo menos 1.')
        return dados
