"""Conversa com a API do Authentik: confere a senha no login e cria o usuário no cadastro."""
import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


class AuthentikErro(Exception):
    """Falha ao falar com o Authentik. A mensagem pode ser mostrada ao usuário."""


class UsuarioJaExiste(AuthentikErro):
    """Já existe um usuário com este e-mail no Authentik."""


def _chamar(metodo, caminho, **kwargs):
    """Chama a API (com o token de serviço) e devolve a resposta."""
    url = f'{settings.AUTHENTIK_URL}/api/v3/{caminho}'
    cabecalhos = {'Authorization': f'Bearer {settings.AUTHENTIK_API_TOKEN}'}
    try:
        return requests.request(metodo, url, headers=cabecalhos, timeout=10, **kwargs)
    except requests.RequestException as erro:
        logger.error('Authentik fora do ar ou inacessível: %s', erro)
        raise AuthentikErro('Não foi possível falar com o servidor de login agora. Tente de novo em instantes.') from erro


def _corpo(resposta):
    """Corpo JSON da resposta, ou {} se não for um JSON."""
    try:
        corpo = resposta.json()
    except ValueError:
        return {}
    return corpo if isinstance(corpo, dict) else {}


def criar_usuario(email, nome_completo, senha):
    """Cria o usuário no Authentik (o e-mail é o nome de usuário) e define a senha. Devolve o id dele."""
    resposta = _chamar('post', 'core/users/', json={
        'username': email,
        'name': nome_completo,
        'email': email,
        'is_active': True,
    })
    if resposta.status_code == 400 and 'username' in _corpo(resposta):
        raise UsuarioJaExiste('Já existe uma conta com este e-mail.')
    if resposta.status_code != 201:
        logger.error('Authentik recusou criar usuário: %s %s', resposta.status_code, resposta.text[:300])
        raise AuthentikErro('Não foi possível criar a conta agora. Tente de novo em instantes.')

    pk = _corpo(resposta)['pk']

    # sem senha o usuário não consegue entrar: se falhar, desfaz a criação
    resposta = _chamar('post', f'core/users/{pk}/set_password/', json={'password': senha})
    if resposta.status_code != 204:
        logger.error('Authentik recusou definir a senha: %s %s', resposta.status_code, resposta.text[:300])
        remover_usuario(pk)
        raise AuthentikErro('Não foi possível definir a senha. Tente de novo com outra senha.')
    return pk


def remover_usuario(pk):
    """Apaga um usuário do Authentik (usado para desfazer um cadastro que falhou). Nunca levanta erro."""
    try:
        resposta = _chamar('delete', f'core/users/{pk}/')
    except AuthentikErro:
        return
    if resposta.status_code != 204:
        logger.error('Não foi possível remover o usuário %s do Authentik: %s', pk, resposta.status_code)


# ---------------------------------------------------------------------------
# Login: confere e-mail e senha executando o fluxo de login do Authentik pela API
# (o mesmo caminho que a tela de login do Authentik usa por baixo).
# ---------------------------------------------------------------------------

# etapas que o site sabe responder; outras (ex.: segundo fator) não são suportadas
_IDENTIFICACAO = 'ak-stage-identification'
_SENHA = 'ak-stage-password'
_FIM = 'xak-flow-redirect'
_NEGADO = 'ak-stage-access-denied'


def _passo(sessao, metodo, url, corpo=None):
    """Envia um passo do fluxo e devolve o próximo desafio (um dicionário com 'component')."""
    try:
        resposta = sessao.request(metodo, url, json=corpo, timeout=10)
    except requests.RequestException as erro:
        logger.error('Authentik fora do ar ou inacessível: %s', erro)
        raise AuthentikErro('Não foi possível falar com o servidor de login agora. Tente de novo em instantes.') from erro

    desafio = _corpo(resposta)
    if resposta.status_code not in (200, 400) or 'component' not in desafio:
        logger.error('Resposta inesperada do fluxo de login: %s %s', resposta.status_code, resposta.text[:300])
        raise AuthentikErro('Não foi possível entrar agora. Tente de novo em instantes.')
    return desafio


def autenticar(identificador, senha):
    """Confere e-mail (ou nome de usuário) e senha no Authentik.

    Devolve os dados do usuário (email, name...) se estiverem certos, ou None se estiverem errados.
    Levanta AuthentikErro se o Authentik estiver fora do ar ou pedir uma etapa não suportada.
    """
    url = f'{settings.AUTHENTIK_URL}/api/v3/flows/executor/{settings.AUTHENTIK_LOGIN_FLOW}/'

    # o fluxo guarda o andamento na sessão (cookies): todos os passos usam a mesma sessão
    with requests.Session() as sessao:
        sessao.headers['Accept'] = 'application/json'
        desafio = _passo(sessao, 'get', url)

        # identificação -> senha -> fim; o limite evita ficar em laço se o fluxo mudar
        for _ in range(5):
            etapa = desafio.get('component')

            if etapa == _IDENTIFICACAO:
                resposta = {'component': etapa, 'uid_field': identificador}
                if desafio.get('password_fields'):  # estágio configurado com a senha na mesma tela
                    resposta['password'] = senha
                desafio = _passo(sessao, 'post', url, resposta)
                if desafio.get('component') == etapa and desafio.get('response_errors'):
                    return None  # usuário não encontrado (ou senha errada, na tela única)

            elif etapa == _SENHA:
                desafio = _passo(sessao, 'post', url, {'component': etapa, 'password': senha})
                if desafio.get('component') == etapa and desafio.get('response_errors'):
                    return None  # senha errada

            elif etapa == _NEGADO:
                return None  # o Authentik negou (conta desativada, bloqueio por tentativas...)

            elif etapa == _FIM:
                # senha certa: a sessão agora é do usuário; pergunta quem ele é
                try:
                    resposta = sessao.get(f'{settings.AUTHENTIK_URL}/api/v3/core/users/me/', timeout=10)
                except requests.RequestException as erro:
                    raise AuthentikErro('Não foi possível entrar agora. Tente de novo em instantes.') from erro
                usuario = _corpo(resposta).get('user')
                if resposta.status_code != 200 or not usuario:
                    logger.error('Login concluído, mas users/me falhou: %s', resposta.status_code)
                    raise AuthentikErro('Não foi possível entrar agora. Tente de novo em instantes.')
                return usuario

            else:
                logger.error('Etapa do fluxo de login não suportada pelo site: %s', etapa)
                raise AuthentikErro('Esta conta exige uma etapa de login que o site ainda não suporta. Fale com o administrador.')

    logger.error('Fluxo de login não terminou depois de várias etapas')
    raise AuthentikErro('Não foi possível entrar agora. Tente de novo em instantes.')
