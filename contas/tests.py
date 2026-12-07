from decimal import Decimal
from unittest import mock

import requests
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from carrinho.models import Carrinho, ItemCarrinho
from eventos.models import Lote
from eventos.tests import criar_evento

from . import authentik
from .models import Conta

# o Authentik é simulado nos testes: nenhuma chamada sai para a rede
CONFIG = dict(
    AUTHENTIK_URL='http://authentik.teste',
    AUTHENTIK_LOGIN_FLOW='fluxo-login',
    AUTHENTIK_API_TOKEN='token-teste',
    AUTHENTIK_RECOVERY_URL='',
)

URL_FLUXO = 'http://authentik.teste/api/v3/flows/executor/fluxo-login/'
USUARIO_ANA = {'pk': 9, 'username': 'ana@exemplo.com', 'email': 'ana@exemplo.com', 'name': 'Ana Souza'}


def _resposta(status, corpo=None):
    """Resposta falsa da API do Authentik."""
    resposta = mock.Mock()
    resposta.status_code = status
    resposta.json.return_value = corpo if corpo is not None else {}
    resposta.text = ''
    return resposta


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


@override_settings(**CONFIG)
class AuthentikApiTests(TestCase):
    def test_cria_o_usuario_e_define_a_senha(self):
        with mock.patch('contas.authentik.requests.request', side_effect=[_resposta(201, {'pk': 7}), _resposta(204)]) as chamada:
            pk = authentik.criar_usuario('ana@exemplo.com', 'Ana Souza', 'senha-segura-123')

        self.assertEqual(pk, 7)
        (metodo1, url1), dados1 = chamada.call_args_list[0][0], chamada.call_args_list[0][1]
        self.assertEqual((metodo1, url1), ('post', 'http://authentik.teste/api/v3/core/users/'))
        self.assertEqual(dados1['json']['username'], 'ana@exemplo.com')
        self.assertEqual(dados1['headers']['Authorization'], 'Bearer token-teste')
        (metodo2, url2), dados2 = chamada.call_args_list[1][0], chamada.call_args_list[1][1]
        self.assertEqual((metodo2, url2), ('post', 'http://authentik.teste/api/v3/core/users/7/set_password/'))
        self.assertEqual(dados2['json'], {'password': 'senha-segura-123'})

    def test_usuario_ja_existente(self):
        resposta = _resposta(400, {'username': ['This field must be unique.']})
        with mock.patch('contas.authentik.requests.request', return_value=resposta):
            with self.assertRaises(authentik.UsuarioJaExiste):
                authentik.criar_usuario('ana@exemplo.com', 'Ana Souza', 'senha-segura-123')

    def test_senha_recusada_desfaz_a_criacao_do_usuario(self):
        respostas = [_resposta(201, {'pk': 7}), _resposta(400), _resposta(204)]
        with mock.patch('contas.authentik.requests.request', side_effect=respostas) as chamada:
            with self.assertRaises(authentik.AuthentikErro):
                authentik.criar_usuario('ana@exemplo.com', 'Ana Souza', 'senha-segura-123')

        # a terceira chamada apaga o usuário criado
        self.assertEqual(chamada.call_args_list[2][0], ('delete', 'http://authentik.teste/api/v3/core/users/7/'))

    def test_authentik_fora_do_ar(self):
        with mock.patch('contas.authentik.requests.request', side_effect=requests.ConnectionError('fora')):
            with self.assertRaises(authentik.AuthentikErro):
                authentik.criar_usuario('ana@exemplo.com', 'Ana Souza', 'senha-segura-123')


@override_settings(**CONFIG)
class RegistrarTests(TestCase):
    DADOS = {
        'nome': 'Ana', 'sobrenome': 'Souza', 'email': 'ana@exemplo.com', 'telefone': '65999990000',
        'senha': 'senha-segura-123', 'confirmar_senha': 'senha-segura-123', 'organizador': 'on',
    }

    def test_cria_o_usuario_no_authentik_e_a_conta_sem_senha_local(self):
        with mock.patch('contas.views.authentik.criar_usuario', return_value=7) as criar:
            resposta = self.client.post(reverse('registrar'), self.DADOS)

        self.assertRedirects(resposta, reverse('login_usuario'), fetch_redirect_response=False)
        criar.assert_called_once_with(email='ana@exemplo.com', nome_completo='Ana Souza', senha='senha-segura-123')
        conta = Conta.objects.get(email='ana@exemplo.com')
        self.assertEqual(conta.telefone, '65999990000')
        self.assertTrue(conta.organizador)
        self.assertFalse(conta.has_usable_password())

    def test_mantem_o_next_depois_do_cadastro(self):
        with mock.patch('contas.views.authentik.criar_usuario', return_value=7):
            resposta = self.client.post(reverse('registrar'), {**self.DADOS, 'next': '/pedidos/finalizar/'})

        self.assertRedirects(resposta, reverse('login_usuario') + '?next=%2Fpedidos%2Ffinalizar%2F', fetch_redirect_response=False)

    def test_senhas_diferentes_mostram_erro_e_nao_chamam_o_authentik(self):
        with mock.patch('contas.views.authentik.criar_usuario') as criar:
            resposta = self.client.post(reverse('registrar'), {**self.DADOS, 'confirmar_senha': 'outra-coisa-123'})

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'As senhas não conferem.')
        criar.assert_not_called()
        self.assertFalse(Conta.objects.exists())

    def test_senha_fraca_e_recusada(self):
        with mock.patch('contas.views.authentik.criar_usuario') as criar:
            resposta = self.client.post(reverse('registrar'), {**self.DADOS, 'senha': '12345678', 'confirmar_senha': '12345678'})

        self.assertEqual(resposta.status_code, 200)
        criar.assert_not_called()
        self.assertFalse(Conta.objects.exists())

    def test_email_ja_cadastrado_no_site(self):
        Conta.objects.create_user(nome='Ana', sobrenome='Souza', nome_usuario='ana', email='ana@exemplo.com')
        with mock.patch('contas.views.authentik.criar_usuario') as criar:
            resposta = self.client.post(reverse('registrar'), self.DADOS)

        self.assertEqual(resposta.status_code, 200)
        criar.assert_not_called()
        self.assertEqual(Conta.objects.count(), 1)

    def test_email_ja_existente_no_authentik(self):
        with mock.patch('contas.views.authentik.criar_usuario', side_effect=authentik.UsuarioJaExiste('Já existe uma conta com este e-mail.')):
            resposta = self.client.post(reverse('registrar'), self.DADOS)

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'Já existe uma conta com este e-mail.')
        self.assertFalse(Conta.objects.exists())

    def test_falha_no_authentik_nao_cria_a_conta(self):
        with mock.patch('contas.views.authentik.criar_usuario', side_effect=authentik.AuthentikErro('Servidor de login fora do ar.')):
            resposta = self.client.post(reverse('registrar'), self.DADOS)

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'Servidor de login fora do ar.')
        self.assertFalse(Conta.objects.exists())

    def test_falha_ao_criar_a_conta_remove_o_usuario_do_authentik(self):
        with mock.patch('contas.views.authentik.criar_usuario', return_value=7), \
                mock.patch('contas.views.authentik.remover_usuario') as remover, \
                mock.patch('contas.views.Conta.objects.create_user', side_effect=RuntimeError('banco fora')):
            with self.assertRaises(RuntimeError):
                self.client.post(reverse('registrar'), self.DADOS)

        remover.assert_called_once_with(7)


def _desafio(componente, **extra):
    """Desafio (passo) do fluxo de login do Authentik."""
    return _resposta(200, {'component': componente, **extra})


@override_settings(**CONFIG)
class AutenticarTests(TestCase):
    """Conferência de senha pelo fluxo de login do Authentik (requests.Session simulada)."""

    def _sessao(self, passos, me=None):
        sessao = mock.MagicMock()
        sessao.__enter__.return_value = sessao
        sessao.headers = {}
        sessao.request.side_effect = passos
        sessao.get.return_value = me if me is not None else _resposta(200, {'user': USUARIO_ANA})
        return sessao

    def _autenticar(self, sessao, identificador='ana@exemplo.com', senha='senha-segura-123'):
        with mock.patch('contas.authentik.requests.Session', return_value=sessao):
            return authentik.autenticar(identificador, senha)

    def test_senha_certa_devolve_os_dados_do_usuario(self):
        sessao = self._sessao([
            _desafio('ak-stage-identification', password_fields=False),
            _desafio('ak-stage-password'),
            _desafio('xak-flow-redirect', to='/'),
        ])

        self.assertEqual(self._autenticar(sessao), USUARIO_ANA)

        chamadas = sessao.request.call_args_list
        self.assertEqual(chamadas[0][0], ('get', URL_FLUXO))
        self.assertEqual(chamadas[1][0], ('post', URL_FLUXO))
        self.assertEqual(chamadas[1][1]['json'], {'component': 'ak-stage-identification', 'uid_field': 'ana@exemplo.com'})
        self.assertEqual(chamadas[2][1]['json'], {'component': 'ak-stage-password', 'password': 'senha-segura-123'})
        sessao.get.assert_called_once_with('http://authentik.teste/api/v3/core/users/me/', timeout=10)
        self.assertEqual(sessao.headers['Accept'], 'application/json')

    def test_senha_na_mesma_tela_da_identificacao(self):
        sessao = self._sessao([
            _desafio('ak-stage-identification', password_fields=True),
            _desafio('xak-flow-redirect', to='/'),
        ])

        self.assertEqual(self._autenticar(sessao), USUARIO_ANA)
        self.assertEqual(sessao.request.call_args_list[1][1]['json']['password'], 'senha-segura-123')

    def test_senha_errada_devolve_none(self):
        erro = {'password': [{'string': 'Invalid password', 'code': 'invalid'}]}
        sessao = self._sessao([
            _desafio('ak-stage-identification'),
            _desafio('ak-stage-password'),
            _desafio('ak-stage-password', response_errors=erro),
        ])

        self.assertIsNone(self._autenticar(sessao))
        sessao.get.assert_not_called()

    def test_usuario_inexistente_devolve_none(self):
        erro = {'uid_field': [{'string': 'Failed to authenticate.', 'code': 'invalid'}]}
        sessao = self._sessao([
            _desafio('ak-stage-identification'),
            _desafio('ak-stage-identification', response_errors=erro),
        ])

        self.assertIsNone(self._autenticar(sessao))

    def test_acesso_negado_devolve_none(self):
        sessao = self._sessao([
            _desafio('ak-stage-identification'),
            _desafio('ak-stage-password'),
            _desafio('ak-stage-access-denied'),
        ])

        self.assertIsNone(self._autenticar(sessao))

    def test_etapa_nao_suportada_levanta_erro(self):
        sessao = self._sessao([
            _desafio('ak-stage-identification'),
            _desafio('ak-stage-password'),
            _desafio('ak-stage-authenticator-validate'),
        ])

        with self.assertRaises(authentik.AuthentikErro):
            self._autenticar(sessao)

    def test_authentik_fora_do_ar_levanta_erro(self):
        sessao = self._sessao(requests.ConnectionError('fora'))

        with self.assertRaises(authentik.AuthentikErro):
            self._autenticar(sessao)

    def test_resposta_estranha_levanta_erro(self):
        sessao = self._sessao([_resposta(500, {})])

        with self.assertRaises(authentik.AuthentikErro):
            self._autenticar(sessao)


@override_settings(**CONFIG)
class LoginTests(TestCase):
    def setUp(self):
        self.ana = Conta.objects.create_user(nome='Ana', sobrenome='Souza', nome_usuario='ana', email='ana@exemplo.com')

    def _entrar(self, dados=USUARIO_ANA, email='ana@exemplo.com', senha='senha-segura-123', **extra):
        """Envia o formulário de login fingindo a resposta do Authentik."""
        with mock.patch('contas.views.authentik.autenticar', return_value=dados) as autenticar:
            resposta = self.client.post(reverse('login_usuario'), {'email': email, 'senha': senha, **extra})
        self.autenticar = autenticar
        return resposta

    def test_pagina_de_login_tem_o_formulario_do_site(self):
        resposta = self.client.get(reverse('login_usuario'), {'next': '/pedidos/finalizar/'})

        self.assertContains(resposta, 'name="email"')
        self.assertContains(resposta, 'name="senha"')
        self.assertContains(resposta, 'value="/pedidos/finalizar/"')

    @override_settings(AUTHENTIK_RECOVERY_URL='http://authentik.teste/if/flow/recuperar/')
    def test_link_de_recuperar_senha_aparece_quando_configurado(self):
        self.assertContains(self.client.get(reverse('login_usuario')), 'http://authentik.teste/if/flow/recuperar/')

    def test_link_de_recuperar_senha_some_quando_nao_configurado(self):
        self.assertNotContains(self.client.get(reverse('login_usuario')), 'Esqueci minha senha')

    def test_senha_certa_entra_na_conta(self):
        resposta = self._entrar()

        self.assertRedirects(resposta, reverse('home'), fetch_redirect_response=False)
        self.autenticar.assert_called_once_with('ana@exemplo.com', 'senha-segura-123')
        self.assertEqual(int(self.client.session['_auth_user_id']), self.ana.id)
        self.ana.refresh_from_db()
        self.assertIsNotNone(self.ana.ultimo_login)

    def test_senha_errada_mostra_mensagem_e_mantem_o_email(self):
        resposta = self._entrar(dados=None)

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'E-mail ou senha inválidos.')
        self.assertContains(resposta, 'value="ana@exemplo.com"')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_campos_vazios_nem_chamam_o_authentik(self):
        resposta = self._entrar(senha='')

        self.assertContains(resposta, 'E-mail ou senha inválidos.')
        self.autenticar.assert_not_called()

    def test_authentik_fora_do_ar_mostra_a_mensagem_do_erro(self):
        with mock.patch('contas.views.authentik.autenticar', side_effect=authentik.AuthentikErro('Servidor de login fora do ar.')):
            resposta = self.client.post(reverse('login_usuario'), {'email': 'ana@exemplo.com', 'senha': 'x'})

        self.assertContains(resposta, 'Servidor de login fora do ar.')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_volta_para_a_pagina_que_pediu_o_login(self):
        resposta = self._entrar(next='/pedidos/finalizar/')
        self.assertRedirects(resposta, '/pedidos/finalizar/', fetch_redirect_response=False)

    def test_ignora_next_de_outro_site(self):
        resposta = self._entrar(next='http://site-malicioso.com/')
        self.assertRedirects(resposta, reverse('home'), fetch_redirect_response=False)

    def test_acha_a_conta_pelo_email_que_o_authentik_devolve(self):
        # a pessoa digitou o nome de usuário; vale o e-mail confirmado pelo Authentik
        self._entrar(dados={**USUARIO_ANA, 'email': 'ANA@exemplo.com'}, email='ana')

        self.assertEqual(int(self.client.session['_auth_user_id']), self.ana.id)
        self.assertEqual(Conta.objects.count(), 1)

    def test_cria_a_conta_de_quem_so_existe_no_authentik(self):
        self._entrar(dados={'email': 'bruno@exemplo.com', 'name': 'Bruno de Lima Costa'}, email='bruno@exemplo.com')

        bruno = Conta.objects.get(email='bruno@exemplo.com')
        self.assertEqual((bruno.nome, bruno.sobrenome), ('Bruno', 'de Lima Costa'))
        self.assertFalse(bruno.has_usable_password())
        self.assertEqual(int(self.client.session['_auth_user_id']), bruno.id)

    def test_usuario_do_authentik_sem_email_nao_entra(self):
        resposta = self._entrar(dados={'username': 'akadmin', 'email': '', 'name': 'authentik Default Admin'}, email='akadmin')

        self.assertContains(resposta, 'E-mail ou senha inválidos.')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_conta_desativada_no_site_nao_entra(self):
        self.ana.is_active = False
        self.ana.save()

        resposta = self._entrar()

        self.assertContains(resposta, 'E-mail ou senha inválidos.')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_mantem_o_carrinho_de_quem_entra(self):
        evento = criar_evento(publicado=True)
        lote = Lote.objects.create(nome='Inteira', preco=Decimal('40.00'), quantidade=5, evento=evento)
        self.client.get(reverse('adicionar_carrinho', args=[lote.id]))  # visitante ainda sem login

        self._entrar()

        # o carrinho da sessão continua o mesmo depois do login
        self.assertEqual(ItemCarrinho.objects.count(), 1)
        self.assertEqual(Carrinho.objects.get().carrinho_id, self.client.session['carrinho_id'])


@override_settings(**CONFIG)
class LogoutTests(TestCase):
    def setUp(self):
        self.ana = Conta.objects.create_user(nome='Ana', sobrenome='Souza', nome_usuario='ana', email='ana@exemplo.com')
        self.client.force_login(self.ana)

    def test_sair_encerra_a_sessao_e_volta_ao_inicio(self):
        resposta = self.client.get(reverse('logout_usuario'))

        self.assertRedirects(resposta, reverse('home'), fetch_redirect_response=False)
        self.assertNotIn('_auth_user_id', self.client.session)


class VirarOrganizadorTests(TestCase):
    def setUp(self):
        self.ana = Conta.objects.create_user(nome='Ana', sobrenome='Souza', nome_usuario='ana', email='ana@exemplo.com')
        self.client.force_login(self.ana)

    def test_get_mostra_a_confirmacao_sem_mudar_a_conta(self):
        resposta = self.client.get(reverse('virar_organizador'))

        self.assertContains(resposta, 'Ativar área de organizador')
        self.ana.refresh_from_db()
        self.assertFalse(self.ana.organizador)

    def test_post_ativa_a_area_de_organizador(self):
        resposta = self.client.post(reverse('virar_organizador'))

        self.assertRedirects(resposta, reverse('meus_eventos'), fetch_redirect_response=False)
        self.ana.refresh_from_db()
        self.assertTrue(self.ana.organizador)

    def test_quem_ja_e_organizador_vai_direto_para_meus_eventos(self):
        self.ana.organizador = True
        self.ana.save()

        resposta = self.client.get(reverse('virar_organizador'))

        self.assertRedirects(resposta, reverse('meus_eventos'), fetch_redirect_response=False)

    def test_sem_login_vai_para_o_login(self):
        self.client.logout()
        url = reverse('virar_organizador')
        resposta = self.client.get(url)
        self.assertRedirects(resposta, f"{reverse('login_usuario')}?next={url}", fetch_redirect_response=False)
