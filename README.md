# Arakaia

Site de divulgação de eventos e venda de ingressos com QR code, feito em Django.
Projeto da disciplina de Engenharia de Software (IFMT). O mesmo código é usado na
disciplina de Programação Web.

- **Organizador:** cadastra eventos e lotes de ingresso e publica o evento.
- **Participante:** coloca ingressos no carrinho, paga (pagamento simulado) e recebe
  cada ingresso com código único e QR code.
- **Administrador:** mantém categorias e usuários pela área administrativa do Django.

## Tecnologias

Python 3.12, Django 5.2, Bootstrap 5, SQLite ou PostgreSQL 17, pgAdmin, Docker.

O projeto roda de dois jeitos, sem mudar o código:

| | Sem `.env` | Com `.env` |
|---|---|---|
| Banco | SQLite | PostgreSQL (Docker) |
| Como rodar | venv + `runserver` | `docker compose up -d` |

## Rodar com venv e SQLite

```bash
git clone git@github.com:gitvinidev/ARAKAIA-IFMT.git
cd ARAKAIA-IFMT
git checkout develop

python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Site em http://localhost:8000 e área administrativa em http://localhost:8000/admin.
Cadastre as categorias pelo admin.

## Rodar com Docker (PostgreSQL e pgAdmin)

```bash
cp .env.example .env              # troque as senhas e a chave antes de subir
docker compose up -d
docker compose exec web python manage.py migrate
docker compose exec web python manage.py createsuperuser
```

| Serviço | Endereço |
|---|---|
| Site | http://localhost:8000 |
| pgAdmin | http://localhost:5050 (login com `PGADMIN_DEFAULT_EMAIL` e `PGADMIN_DEFAULT_PASSWORD` do `.env`) |
| PostgreSQL | `localhost:5433` (dentro do Docker: `db:5432`) |

O PostgreSQL grava a senha do `.env` na primeira vez que sobe. Para trocar depois, é
preciso apagar o volume (`docker compose down -v`), o que apaga os dados do banco.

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
docs/         requisitos, modelagem, backlog e BPDs
```

O diagrama de classes (`docs/modelagem/classes/`) mostra os models, forms e views de
cada aplicação. Os templates indicam no topo a view e as variáveis que esperam.

## Testes

```bash
python manage.py test
```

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

Depois abra um pull request para `develop`. O outro membro da equipe revisa antes do merge.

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
| `build` | dependências, Docker, configuração do projeto | `build: adiciona Authentik ao docker-compose` |
| `ci` | integração contínua | `ci: roda os testes no GitHub Actions` |
| `chore` | outras tarefas de manutenção | `chore: atualiza o .gitignore` |
