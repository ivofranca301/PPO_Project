Execução

criar ambiente virtual (opc)
python -m venv .venv

instalar dependências
pip install -r requirements.txt

executar aplicação
python web/web_app.py

usar conta teste para verificação de funcionalidades com tarefas predefinidas

CASAL: CASAL-FC3C16
pass: 1234








SmartHome Couple Planner
Descrição

O SmartHome Couple Planner é uma aplicação desenvolvida em Python para apoiar a gestão e distribuição de tarefas domésticas entre dois membros de um casal.

O sistema permite:

Registar tarefas domésticas

Atribuí-las de forma organizada

Controlar o estado das tarefas (pendente, atribuída, concluída)

Analisar a carga de trabalho de cada elemento

Gerar relatórios e estatísticas, incluindo visualizações com Plotly

O projeto foi desenvolvido no âmbito da unidade curricular de Programação por Objetos, aplicando princípios de orientação a objetos e boas práticas de arquitetura.

Funcionalidades principais
Gestão de tarefas

Criação de tarefas com:

Descrição

Duração (minutos)

Prioridade (ALTA, MEDIA, BAIXA)

Estados:

PENDENTE

ATRIBUIDA

CONCLUIDA

Atribuição automática a utilizadores

Conclusão de tarefas

Reagendamento e troca de tarefas

Gestão de utilizadores

Autenticação por código de casal + PIN

Seleção do utilizador ativo (Pessoa A ou Pessoa B)

Definição de horários de indisponibilidade

Estatísticas e relatórios

Resumo por utilizador:

Número de tarefas por estado

Minutos totais de trabalho

Indicadores gerais:

Total de tarefas

Pendentes / Atribuídas / Concluídas

Exportação:

JSON

CSV

Relatório HTML com gráficos Plotly:

Distribuição de tarefas por utilizador

Distribuição por prioridade