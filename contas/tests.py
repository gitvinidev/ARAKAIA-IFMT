from django.contrib.auth import get_user_model
from django.test import TestCase


class ContaTests(TestCase):
    def test_create_user_usa_email_e_guarda_senha_com_hash(self):
        conta = get_user_model().objects.create_user(
            nome='Marina', sobrenome='Campos', nome_usuario='marina',
            email='Marina@Exemplo.com', password='senha-segura-123',
        )
        self.assertEqual(conta.email, 'Marina@exemplo.com')
        self.assertTrue(conta.check_password('senha-segura-123'))
        self.assertNotEqual(conta.password, 'senha-segura-123')
        self.assertFalse(conta.organizador)
        self.assertFalse(conta.is_admin)

    def test_create_superuser_libera_o_admin(self):
        conta = get_user_model().objects.create_superuser(
            nome='Admin', sobrenome='Arakaia', nome_usuario='admin',
            email='admin@exemplo.com', password='senha-segura-123',
        )
        self.assertTrue(conta.is_admin)
        self.assertTrue(conta.is_staff)
        self.assertTrue(conta.is_superadmin)
        self.assertTrue(conta.has_perm('qualquer.permissao'))
