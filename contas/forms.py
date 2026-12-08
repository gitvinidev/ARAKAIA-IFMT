from django import forms
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from .models import Conta


class RegistroForm(forms.ModelForm):
    """Formulário de cadastro: campos da Conta + senha e confirmação."""
    # campos extras que não existem no model
    senha = forms.CharField(widget=forms.PasswordInput(attrs={'placeholder': 'Senha'}))
    confirmar_senha = forms.CharField(widget=forms.PasswordInput(attrs={'placeholder': 'Confirme a senha'}))

    # campos que vêm do model Conta e seus rótulos
    class Meta:
        model = Conta
        fields = ['nome', 'sobrenome', 'email', 'telefone', 'organizador']
        labels = {
            'email': 'E-mail',
            'organizador': 'Sou organizador de eventos',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # coloca a classe do Bootstrap e o placeholder em todos os campos
        for nome_campo, campo in self.fields.items():
            if nome_campo == 'organizador':
                campo.widget.attrs['class'] = 'form-check-input'
            else:
                campo.widget.attrs['class'] = 'form-control'
                campo.widget.attrs.setdefault('placeholder', campo.label)

    # confere se as duas senhas são iguais
    def clean(self):
        # pega as duas senhas digitadas
        dados = super().clean()
        senha = dados.get('senha')
        confirmar_senha = dados.get('confirmar_senha')
        # erro geral do formulário se forem diferentes
        if senha and confirmar_senha and senha != confirmar_senha:
            raise forms.ValidationError('As senhas não conferem.')
        # regras de senha do settings (tamanho mínimo, senha comum, só números)
        if senha:
            try:
                validate_password(senha)
            except ValidationError as erro:
                self.add_error('senha', erro)
        return dados
