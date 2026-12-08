# Arakaia

[![CI](https://github.com/gitvinidev/ARAKAIA-IFMT/actions/workflows/ci.yml/badge.svg?branch=develop)](https://github.com/gitvinidev/ARAKAIA-IFMT/actions/workflows/ci.yml)

Apresentação em video:

https://drive.google.com/drive/folders/1zUwe9Bclsi5PhrtXgFIJ-P1eOgq4cLh-?usp=sharing

Site de divulgação de eventos e venda de ingressos com QR code, feito em Django.
Projeto da disciplina de Engenharia de Software (IFMT). O mesmo código é usado na
disciplina de Programação Web.

- **Organizador:** cadastra eventos e lotes de ingresso e publica o evento.
- **Participante:** coloca ingressos no carrinho, paga (pagamento simulado) e recebe
  cada ingresso com código único e QR code.
- **Administrador:** mantém categorias e usuários pela área administrativa do Django.

## Tecnologias

Python 3.12, Django 5.2, Bootstrap 5, PostgreSQL 17, pgAdmin, Docker e Authentik.
O Authentik guarda as senhas e roda num Docker Compose próprio (veja "Login (Authentik)").

O projeto roda de três jeitos, sem mudar o código:

| | Desenvolvimento (nosso padrão) | Tudo no Docker (demo e entrega) | Sem `.env` |
|---|---|---|---|
| Banco | PostgreSQL no Docker | PostgreSQL no Docker | SQLite |
| Django | venv + `runserver` | container `web` | venv + `runserver` |

## Primeira vez

```bash
git clone git@github.com:gitvinidev/ARAKAIA-IFMT.git
cd ARAKAIA-IFMT
git checkout develop

python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
```

No `.env`, troque a chave do Django e as senhas. A senha do banco aparece em
**duas linhas**, `POSTGRES_PASSWORD` e `DATABASE_URL`, e tem que ser a mesma nas duas.
Faça isso antes de subir o banco pela primeira vez: o PostgreSQL grava a senha na
primeira subida e, para trocar depois, é preciso apagar o volume
(`docker compose down -v`), o que apaga os dados do banco.

## Desenvolvimento: PostgreSQL no Docker e Django no venv

```bash
docker compose up -d db pgadmin   # sobe só o PostgreSQL e o pgAdmin
source venv/bin/activate
python manage.py migrate
python manage.py createsuperuser  # só na primeira vez
python manage.py runserver
```

Para desligar o banco: `docker compose stop`. Os dados ficam guardados no volume.

| Serviço | Endereço |
|---|---|
| Site | http://localhost:8000 (admin em http://localhost:8000/admin) |
| pgAdmin | http://localhost:5050 (login com `PGADMIN_DEFAULT_EMAIL` e `PGADMIN_DEFAULT_PASSWORD` do `.env`) |
| PostgreSQL | `localhost:5433`, banco e usuário `arakaia` (dentro do Docker: `db:5432`) |

Para cadastrar o servidor no pgAdmin, use o host `db`, a porta `5432`, o usuário
`arakaia` e a senha de `POSTGRES_PASSWORD`. Cadastre as categorias pelo admin do Django.

## Tudo no Docker

```bash
docker compose up -d
docker compose exec web python manage.py migrate
docker compose exec web python manage.py createsuperuser
```

Não rode o `runserver` do venv ao mesmo tempo: os dois usam a porta 8000.

## Sem Docker (SQLite)

Sem o arquivo `.env`, ou com a linha `DATABASE_URL` comentada, o Django usa o SQLite
e não precisa do Docker. É o modo usado na entrega de Programação Web.

## Login (Authentik)

As senhas ficam no Authentik, que roda separado do projeto. As telas de entrar e criar
conta continuam sendo as do site. O passo a passo para subir e configurar o Authentik,
e as variáveis `AUTHENTIK_*` do `.env`, estão em `docs/authentik.md`. Sem o Authentik
no ar, o site abre, mas entrar e criar conta mostram um aviso de erro.

## Estrutura

```
arakaia/      configurações do projeto (settings.py, urls.py)
contas/       Conta (usuário com login por e-mail), cadastro, login e logout
categorias/   Categoria e o menu de categorias (processador de contexto)
eventos/      Evento e Lote, página inicial, detalhes, área do organizador
carrinho/     Carrinho e ItemCarrinho, ligados à sessão
pedidos/      Pedido e Ingresso (código uuid4 e QR code), compra e "Meus ingressos"
templates/    base.html, includes/ e uma pasta por aplicação
static/       CSS do projeto
docs/         requisitos, BPDs, modelagem, arquitetura e gestão (índice em docs/README.md)
```

O diagrama de classes (`docs/modelagem/classes/`) mostra os models, forms e views de
cada aplicação. Os templates indicam no topo a view e as variáveis que esperam.

## Testes

```bash
python manage.py test
```

Com cobertura de testes (instala o `coverage` pelo `requirements-dev.txt`):

```bash
pip install -r requirements-dev.txt
coverage run manage.py test
coverage report      # porcentagem por arquivo
coverage html        # relatório em htmlcov/index.html
```

O que fica fora da medição (migrations, venv, arquivos de teste) está no `.coveragerc`.

### Integração contínua

A cada push e pull request para `develop` ou `main`, o GitHub Actions
(`.github/workflows/ci.yml`) instala as dependências, sobe um PostgreSQL 17, roda o
`manage.py check`, confere se falta alguma migration e executa os testes com cobertura.
O resultado aparece no pull request, e o relatório fica no resumo da execução, na aba
Actions.

## Fluxo de trabalho (Git Flow)

| Branch | Para quê |
|---|---|
| `main` | Versões entregues. Só recebe merge de `release/*` e `hotfix/*`. |
| `develop` | Integração. É daqui que sai toda feature. |
| `feature/<nome>` | Uma tarefa do backlog. Sai de `develop` e volta para `develop` por pull request. |
| `release/<versão>` | Preparação de uma entrega. Sai de `develop`, vai para `main` e `develop`. |
| `hotfix/<nome>` | Correção urgente em `main`. Volta para `main` e `develop`. |

Para começar uma tarefa:

```bash
git checkout develop
git pull
git checkout -b feature/carrinho-na-sessao
# ... commits ...
git push -u origin feature/carrinho-na-sessao
```

Depois abra um pull request para `develop`. O merge é feito depois que o CI passa.

## Convenção de commits

Seguimos o [Conventional Commits](https://www.conventionalcommits.org/pt-br/v1.0.0/):
`tipo: descrição curta no presente`, em português.

| Tipo | Quando usar | Exemplo |
|---|---|---|
| `feat` | nova funcionalidade | `feat: adiciona página do carrinho` |
| `fix` | correção de erro | `fix: impede compra acima da quantidade do lote` |
| `docs` | documentação | `docs: adiciona BPD de comprar ingresso` |
| `test` | testes | `test: cobre a publicação de evento sem lote` |
| `refactor` | mudança de código sem mudar o comportamento | `refactor: separa o cálculo do total do carrinho` |
| `style` | formatação, sem mudar o código | `style: organiza imports das views` |
| `build` | dependências, Docker, configuração do projeto | `build: adiciona o requests para a API do Authentik` |
| `ci` | integração contínua | `ci: roda os testes no GitHub Actions` |
| `chore` | outras tarefas de manutenção | `chore: atualiza o .gitignore` |
