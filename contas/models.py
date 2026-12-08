from django.contrib.auth.models import AbstractBaseUser, BaseUserManager
from django.db import models


class ContaManager(BaseUserManager):
    """Cria usuários comuns e superusuários da Conta."""

    def create_user(self, nome, sobrenome, nome_usuario, email, password=None):
        if not email:
            raise ValueError('O usuário precisa ter um e-mail.')
        if not nome_usuario:
            raise ValueError('O usuário precisa ter um nome de usuário.')

        usuario = self.model(
            email=self.normalize_email(email),
            nome_usuario=nome_usuario,
            nome=nome,
            sobrenome=sobrenome,
        )
        usuario.set_password(password)
        usuario.save(using=self._db)
        return usuario

    def create_superuser(self, nome, sobrenome, nome_usuario, email, password):
        usuario = self.create_user(
            nome=nome,
            sobrenome=sobrenome,
            nome_usuario=nome_usuario,
            email=email,
            password=password,
        )
        usuario.is_admin = True
        usuario.is_staff = True
        usuario.is_active = True
        usuario.is_superadmin = True
        usuario.save(using=self._db)
        return usuario


class Conta(AbstractBaseUser):
    """Usuário do Arakaia. Faz login com o e-mail."""

    nome = models.CharField(max_length=50)
    sobrenome = models.CharField(max_length=50)
    nome_usuario = models.CharField(max_length=50, unique=True)
    email = models.EmailField(max_length=100, unique=True)
    telefone = models.CharField(max_length=50, blank=True)
    organizador = models.BooleanField(default=False)

    data_criacao = models.DateTimeField(auto_now_add=True)
    ultimo_login = models.DateTimeField(null=True, blank=True)

    # Campos que o AbstractBaseUser precisa para funcionar com a área administrativa
    is_admin = models.BooleanField(default=False)
    is_staff = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    is_superadmin = models.BooleanField(default=False)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['nome_usuario', 'nome', 'sobrenome']

    objects = ContaManager()

    class Meta:
        verbose_name = 'conta'
        verbose_name_plural = 'contas'

    def __str__(self):
        return self.email

    def has_perm(self, perm, obj=None):
        return self.is_admin

    def has_module_perms(self, app_label):
        return True
