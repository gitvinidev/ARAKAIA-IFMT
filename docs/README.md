# Documentação do Arakaia

Documentos da disciplina de Engenharia de Software. Os `.drawio` abrem no
[draw.io](https://app.diagrams.net) e os `.bpmn` no Bizagi Modeler (ou em qualquer
ferramenta BPMN 2.0).

## requisitos/

| Arquivo | Conteúdo |
|---|---|
| `cenario` | Contexto, situação atual (AS-IS), situação proposta (TO-BE), atores e escopo |
| `visao` | Documento de Visão (versão 3.0): escopo, envolvidos, RF001 a RF010 e RNF001 a RNF003 |
| `casos_de_uso` | Casos de uso descritivos 1 a 9 |
| `especificacao_de_casos_de_uso` | Especificação dos casos de uso 1, 3, 4, 5, 6 e 8 (modelo de interação ator × sistema), com exceções, alternativas, regras, interface e dicionário de dados, ligada aos BPDs |
| `diagrama_de_caso_de_uso` | Diagrama UML com os 4 atores e os casos de uso 1 a 9 |

## bpm/

BPDs da situação proposta (TO-BE): visão geral, criar e publicar evento e comprar ingresso.

## modelagem/

| Pasta | Conteúdo |
|---|---|
| `conceitual/` | Modelagem conceitual: entidades do domínio e suas ligações |
| `classes/` | Diagrama de classes: models (parte 1) e forms, views e processadores de contexto (parte 2) |
| `sequencia/` | Diagramas de sequência dos casos de uso 3, 4 e 6 |
| `der/` | Diagrama entidade-relacionamento com as tabelas do PostgreSQL |

Nesta pasta, só o `.drawio` e o `.png` vão para o Git; as versões `.odt` e `.pdf`
ficam no computador de quem gerou.

## arquitetura/

Diagrama de arquitetura (Docker Compose do projeto, Django, PostgreSQL, pgAdmin e o Authentik em compose próprio) e
tabela de tecnologias com a justificativa de cada escolha.

## gestao/

| Arquivo | Conteúdo |
|---|---|
| `moscow_e_historias` | Perfis de usuário, histórias com critério de aceite e priorização MoSCoW |
| `metodologia` | Registro da metodologia (Kanban): quadro, papéis, comunicação, fluxo de trabalho, linha do tempo e lições aprendidas |
| `metricas` | Métricas do projeto (gerado por `gerar_metricas.py`) |
| `backlog.csv` | Backlog da equipe (fica só no computador, fora do Git); o quadro público está no GitHub Projects: https://github.com/users/gitvinidev/projects/3 |

## authentik.md

Como funcionam as aplicações `contas` e `pedidos` com o Authentik e o passo a passo para
subir e configurar o Authentik (com o Mailpit para os e-mails de teste).

## contas-e-pedidos.md

Guia que orientou a implementação de `contas` e `pedidos`: o que cada view faz e o que
mudou nas outras aplicações.
