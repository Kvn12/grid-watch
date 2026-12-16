
# GridWatch — Documento de Handover

**Projeto:** GridWatch
**Objetivo:** Desenvolver uma aplicação pessoal para acompanhar a Fórmula 1, com foco inicial em calendário, programação dos finais de semana e resultados das sessões.
**Documento:** Handover técnico e plano inicial de desenvolvimento
**Status:** Planejamento concluído; início da implementação.

---

## 1. Visão geral do projeto

O GridWatch será uma aplicação pessoal, hospedada em um servidor doméstico, para centralizar informações sobre a temporada de Fórmula 1.

A ideia é construir uma solução própria, com backend responsável por coletar, organizar e disponibilizar os dados por meio de uma API. Futuramente, diferentes interfaces poderão consumir essa API, como uma aplicação web, um aplicativo Android e um widget para a tela inicial do celular.

O projeto deve priorizar:

- Baixo custo, preferencialmente custo zero.
- Uso de APIs públicas e gratuitas.
- Simplicidade e facilidade de manutenção.
- Código organizado e modular, permitindo evolução futura.
- Armazenamento local dos dados para reduzir dependência das APIs externas.
- Horários apresentados no fuso de Brasília (`America/Sao_Paulo`).

O projeto também tem um propósito de aprendizado e desenvolvimento pessoal. Portanto, é desejável adotar boas práticas de engenharia de software, documentação, testes e controle de versão, sem criar complexidade desnecessária.

## 2. Escopo da primeira versão (MVP)

A primeira versão será deliberadamente simples.

### Funcionalidades incluídas

**2.1. Calendário da temporada**

- Consultar os Grandes Prêmios da temporada.
- Identificar o próximo GP.
- Exibir informações do evento: nome, país, circuito e datas.
- Exibir a programação completa do final de semana.
- Incluir treinos livres, classificação, sprint shootout, sprint e corrida, conforme o formato de cada GP.
- Converter todos os horários para o fuso de Brasília.

**2.2. Resultados das sessões**

- Consultar os resultados de cada sessão após sua realização.
- Exibir a classificação dos pilotos nas sessões.
- Armazenar os resultados localmente.
- Permitir consultar resultados de GPs anteriores.

**2.3. Atualização automática dos dados**

- Atualizar o calendário periodicamente.
- Identificar sessões já encerradas.
- Consultar os resultados até que estejam disponíveis na API.
- Persistir os dados no banco de dados.
- Evitar consultas desnecessárias e respeitar os limites das APIs utilizadas.

### Funcionalidades fora do MVP

As funcionalidades abaixo são ideias para versões futuras e não devem ser implementadas agora:

- Dados ao vivo durante as sessões.
- Telemetria em tempo real.
- Acompanhamento de Race Control, bandeiras, Safety Car e punições.
- Notícias e resumos de notícias.
- Integração com inteligência artificial.
- Aplicativo Android.
- Widget Android.
- Notificações push.
- Sistema de usuários e autenticação para compartilhamento com amigos.

A arquitetura deve permitir essas evoluções, mas não devemos antecipá-las no desenvolvimento inicial.

---

## 3. Fontes de dados

A prioridade é utilizar serviços gratuitos, sem contratar APIs pagas.

### 3.1. OpenF1 — fonte principal

Site: https://openf1.org/
Documentação: https://openf1.org/docs/
API: https://api.openf1.org/v1/

A OpenF1 é uma API comunitária e independente, não oficial e não associada à F1, FIA ou FOM.

Características relevantes para o projeto:

- Plano gratuito sem necessidade de autenticação.
- Disponibiliza dados históricos desde 2023.
- Possui endpoints para reuniões, sessões e resultados.
- Os dados de sessões encerradas ficam disponíveis gratuitamente.
- O acesso a dados ao vivo durante as sessões exige plano pago.
- Limite gratuito informado: 3 requisições por segundo e 30 por minuto.

O plano gratuito atende ao escopo inicial. Não contratar o plano pago.

**Endpoints importantes:**

Calendário de uma temporada:

```http
GET https://api.openf1.org/v1/meetings?year=2026
```

Sessões da temporada:

```http
GET https://api.openf1.org/v1/sessions?year=2026
```

Resultados de uma sessão:

```http
GET https://api.openf1.org/v1/session_result?session_key=ID
```

O identificador `session_key` deve ser obtido a partir dos dados de sessões retornados pela API.

**Atenção:** a OpenF1 pode não disponibilizar antecipadamente o calendário de uma temporada futura. O sistema deve lidar com essa possibilidade sem assumir que os dados estarão disponíveis em uma data específica.

Também é importante considerar que a disponibilidade dos resultados pode ter algum atraso após o encerramento de uma sessão.

### 3.2. Jolpica-F1 — fonte complementar

Site: https://jolpi.ca/
Documentação: https://api.jolpi.ca/docs/

A Jolpica é uma alternativa gratuita, sucessora da Ergast API, especialmente útil para dados históricos, resultados de corridas e classificações de pilotos e construtores.

Exemplo de calendário:

```http
GET https://api.jolpi.ca/f1/alpha/schedules/2026/
```

A Jolpica não precisa ser integrada ao MVP. Ela pode ser considerada posteriormente como fonte complementar ou alternativa para validar determinados dados.

**Diretriz:** começar utilizando exclusivamente a OpenF1. Evitar integrar múltiplas fontes antes de existir uma necessidade concreta.

---

## 4. Arquitetura proposta

A primeira versão será centrada no backend. A interface gráfica não é prioridade neste momento.

### Tecnologias

| Componente           | Tecnologia           | Finalidade                           |
| -------------------- | -------------------- | ------------------------------------ |
| Linguagem            | Python               | Desenvolvimento do backend           |
| API                  | FastAPI              | Disponibilizar os dados do GridWatch |
| Integração externa | HTTPX                | Comunicação com a OpenF1           |
| Banco de dados       | SQLite ou PostgreSQL | Persistência dos dados              |
| Agendamento          | APScheduler          | Atualizações periódicas           |
| Testes               | Pytest               | Testes automatizados                 |
| Infraestrutura       | Docker Compose       | Facilitar a execução no servidor   |

**Decisão sobre o banco de dados:** ainda precisa ser confirmada durante a implementação. Para um MVP pequeno, SQLite é uma alternativa mais simples e suficiente. PostgreSQL pode ser escolhido desde o início caso a intenção seja priorizar uma infraestrutura mais próxima de uma aplicação que crescerá e será compartilhada.

O agente deve avaliar essa escolha e justificar a recomendação antes de implementá-la.

### Fluxo geral

```text
                 OpenF1 API
                     |
                     v
              Data Collectors
                     |
                     v
               Data Services
                     |
                     v
                 Database
                     |
                     v
                FastAPI
                     |
                     v
             Future Interfaces
          (Web / Android / Widget)
```

O backend deve ser a única camada responsável pela comunicação com as fontes externas. As futuras interfaces não devem consultar diretamente a OpenF1.

### Organização sugerida

A estrutura abaixo é uma referência inicial. Pode ser ajustada conforme a implementação evoluir.

```text
gridwatch/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   └── routes/
│   │   ├── collectors/
│   │   ├── database/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── scheduler/
│   │   ├── config.py
│   │   └── main.py
│   ├── tests/
│   ├── requirements.txt
│   └── Dockerfile
│
├── infrastructure/
│   └── docker-compose.yml
│
├── docs/
│   └── architecture.md
│
├── .gitignore
└── README.md
```

Não é necessário criar módulos vazios apenas para preencher essa estrutura. A organização deve acompanhar as necessidades reais do código.

---

## 5. Modelo inicial de dados

O banco deve armazenar os dados necessários para consultar o calendário e os resultados sem depender de uma nova requisição externa a cada acesso.

Entidades sugeridas:

### Seasons

Representa uma temporada.

Campos possíveis:

- `id`
- `year`

### Meetings

Representa um Grande Prêmio.

Campos possíveis:

- `id`
- `meeting_key` — identificador original da OpenF1.
- `season_year`
- `meeting_name`
- `meeting_official_name`
- `location`
- `country_name`
- `circuit_short_name`
- `date_start`
- `date_end`

### Sessions

Representa cada sessão de um GP.

Campos possíveis:

- `id`
- `session_key` — identificador original da OpenF1.
- `meeting_id`
- `session_name`
- `session_type`
- `date_start`
- `date_end`
- `status`
- `last_updated_at`

### SessionResults

Representa os resultados de uma sessão.

Campos possíveis:

- `id`
- `session_id`
- `driver_number`
- `position`
- `number_of_laps`
- `points`
- `gap_to_leader`
- `duration`
- `raw_data` — opcional, para preservar campos adicionais relevantes retornados pela API.

Os campos definitivos devem ser definidos após a análise dos dados reais da OpenF1.

**Importante:** não assumir que todas as sessões possuem os mesmos campos de resultado. Treinos, classificação, sprint e corrida podem apresentar estruturas diferentes. O modelo deve preservar informações relevantes sem descartar dados que possam ser úteis futuramente.

---

## 6. Endpoints da API própria

A API do GridWatch deve oferecer uma interface simples e consistente para futuras aplicações.

Endpoints inicialmente sugeridos:

| Método | Endpoint                           | Descrição                                  |
| ------- | ---------------------------------- | -------------------------------------------- |
| GET     | `/api/v1/health`                 | Verificar se a aplicação está funcionando |
| GET     | `/api/v1/calendar/{year}`        | Consultar calendário de uma temporada       |
| GET     | `/api/v1/calendar/next`          | Consultar o próximo GP                      |
| GET     | `/api/v1/calendar/current`       | Consultar o GP atual, quando aplicável      |
| GET     | `/api/v1/meetings/{id}`          | Consultar detalhes de um GP                  |
| GET     | `/api/v1/meetings/{id}/sessions` | Listar sessões de um GP                     |
| GET     | `/api/v1/sessions/{id}`          | Consultar detalhes de uma sessão            |
| GET     | `/api/v1/sessions/{id}/results`  | Consultar resultados de uma sessão          |

Os endpoints devem retornar dados armazenados localmente, não fazer chamadas desnecessárias à OpenF1 durante cada consulta.

A documentação automática do FastAPI, disponível em `/docs`, deve ser mantida funcional.

---

## 7. Estratégia de atualização dos dados

A aplicação não precisa acompanhar a corrida em tempo real.

A atualização pode funcionar de maneira periódica e econômica.

### Calendário

- Consultar a temporada atual uma vez por dia.
- Atualizar os registros existentes quando houver alterações.
- Evitar duplicações utilizando os identificadores da OpenF1.
- Não apagar dados históricos sem uma justificativa.

### Sessões e resultados

- Consultar e atualizar as sessões conforme necessário.
- Identificar sessões que já deveriam ter terminado.
- Após o encerramento, iniciar consultas periódicas para verificar a disponibilidade dos resultados.
- Utilizar intervalos progressivos para evitar excesso de requisições. Por exemplo: primeira tentativa após 30 minutos, outra 30 minutos depois e, posteriormente, intervalos maiores.
- Quando os resultados estiverem disponíveis, persistir os dados e interromper as consultas recorrentes daquela sessão.

Os intervalos são uma estratégia inicial, não uma garantia de quando os resultados serão publicados.

### Boas práticas

- Respeitar os limites da OpenF1.
- Implementar tratamento de erros e timeout nas requisições HTTP.
- Registrar falhas em logs.
- Não sobrescrever resultados válidos com respostas incompletas ou vazias.
- Implementar operações idempotentes para permitir executar a coleta mais de uma vez sem duplicar registros.
- Registrar a data da última atualização.
- Separar a lógica de coleta da lógica de persistência.

---

## 8. Fuso horário

Um requisito importante do projeto é apresentar todos os horários no horário de Brasília.

Utilizar o identificador:

```python
America/Sao_Paulo
```

Diretrizes:

- Interpretar corretamente os timestamps recebidos da OpenF1.
- Preservar informações de fuso horário.
- Armazenar datas e horários de maneira consistente, preferencialmente em UTC.
- Converter para `America/Sao_Paulo` na camada de apresentação da API.
- Não utilizar simplesmente um deslocamento fixo de três horas: conversões devem considerar as regras de fuso horário.
- Evitar armazenar horários locais sem informação de timezone.

---

## 9. Etapas de desenvolvimento

O desenvolvimento deve acontecer incrementalmente. Cada etapa deve resultar em algo funcional e testável.

### Etapa 1 — Estrutura inicial do projeto

Objetivo: preparar o ambiente de desenvolvimento.

Tarefas:

- Criar a estrutura inicial do repositório.
- Configurar ambiente virtual Python.
- Configurar dependências.
- Criar a aplicação FastAPI.
- Criar endpoint `/health`.
- Configurar Git e `.gitignore`.
- Criar README inicial.
- Configurar Pytest.

Critério de conclusão:

- Aplicação executando localmente.
- Endpoint de saúde respondendo corretamente.
- Testes iniciais passando.

### Etapa 2 — Integração com a OpenF1

Objetivo: consultar os dados externos.

Tarefas:

- Criar um cliente HTTP dedicado à OpenF1.
- Implementar métodos para consultar meetings e sessions.
- Implementar tratamento de erros, timeout e respostas inesperadas.
- Criar testes unitários com respostas simuladas.
- Analisar os campos reais retornados pela API.

Critério de conclusão:

- Conseguir consultar o calendário e as sessões de uma temporada.
- Ter testes que não dependam de chamadas reais à internet.

### Etapa 3 — Persistência dos dados

Objetivo: armazenar os dados localmente.

Tarefas:

- Definir o banco de dados.
- Criar modelos e estrutura de persistência.
- Implementar operações de inserção e atualização.
- Garantir que uma nova coleta não gere duplicações.
- Persistir temporadas, meetings e sessions.

Critério de conclusão:

- Executar a coleta mais de uma vez sem duplicar registros.
- Consultar os dados persistidos mesmo sem acessar a OpenF1.

### Etapa 4 — API do calendário

Objetivo: disponibilizar os dados do calendário por meio da API própria.

Tarefas:

- Implementar os endpoints do calendário.
- Implementar consulta do próximo GP.
- Implementar consulta dos detalhes de um GP.
- Implementar consulta das sessões.
- Converter os horários para Brasília.
- Criar testes de integração.

Critério de conclusão:

- Consultar a temporada e o próximo GP por meio da API do GridWatch.

### Etapa 5 — Resultados das sessões

Objetivo: coletar e disponibilizar os resultados.

Tarefas:

- Analisar a estrutura do endpoint `session_result`.
- Definir como armazenar resultados de diferentes tipos de sessão.
- Implementar a coleta dos resultados.
- Implementar atualização e persistência.
- Criar endpoint de consulta dos resultados.
- Testar sessões com estruturas diferentes.

Critério de conclusão:

- Consultar os resultados de uma sessão encerrada pela API própria.

### Etapa 6 — Agendamento automático

Objetivo: automatizar as atualizações.

Tarefas:

- Configurar APScheduler.
- Implementar atualização diária do calendário.
- Implementar verificação de sessões encerradas.
- Implementar tentativas periódicas de coleta de resultados.
- Registrar logs e falhas.
- Garantir que o agendador não inicie múltiplas instâncias concorrentes da mesma tarefa.

Critério de conclusão:

- A aplicação consegue manter os dados atualizados sem intervenção manual.

### Etapa 7 — Execução no servidor doméstico

Objetivo: preparar a aplicação para execução contínua.

Tarefas:

- Confirmar o sistema operacional e as condições atuais do servidor.
- Configurar Docker e Docker Compose, se necessário.
- Criar configuração de produção.
- Configurar volumes persistentes para o banco de dados.
- Configurar reinicialização automática dos serviços.
- Documentar instalação, atualização, backup e recuperação.

Critério de conclusão:

- Aplicação funcionando no servidor e mantendo os dados após reinicializações.

---

## 10. Diretrizes para o agente de desenvolvimento

O agente que assumir este documento deve seguir algumas orientações.

1. **Começar pequeno:** não implementar todas as funcionalidades de uma vez.
2. **Validar antes de abstrair:** consultar a documentação e exemplos reais da OpenF1 antes de definir os modelos.
3. **Não inventar campos:** os modelos devem refletir os dados efetivamente disponíveis.
4. **Separar responsabilidades:** coleta, serviços, persistência e API devem possuir responsabilidades distintas.
5. **Testar sem depender da internet:** utilizar mocks ou fixtures para os testes automatizados.
6. **Documentar decisões:** registrar decisões arquiteturais relevantes em `docs/architecture.md`.
7. **Manter o README atualizado:** documentar como instalar, executar e testar o projeto.
8. **Evitar dependências desnecessárias:** não instalar Redis, ferramentas de mensageria ou serviços externos sem necessidade concreta.
9. **Não implementar funcionalidades futuras antecipadamente:** notícias, telemetria, Android e widgets não fazem parte do MVP.
10. **Preservar a possibilidade de evolução:** a arquitetura deve permitir adicionar novas fontes e interfaces sem reescrever o núcleo da aplicação.

### Como trabalhar com o Codex

O desenvolvimento deve ser conduzido em pequenas tarefas.

Para cada etapa:

- Analisar a estrutura existente antes de alterar arquivos.
- Explicar brevemente a abordagem proposta.
- Implementar somente o escopo solicitado.
- Executar os testes pertinentes.
- Apresentar um resumo dos arquivos alterados e das decisões tomadas.
- Atualizar a documentação quando necessário.

Evitar reescrever arquivos ou módulos inteiros sem necessidade.

Não avançar para a próxima etapa enquanto a anterior não estiver funcional e testada.

---

## 11. Decisões pendentes

Algumas informações ainda precisam ser confirmadas antes de finalizar a implantação:

- **Banco de dados:** SQLite para simplificar o MVP ou PostgreSQL desde o início.
- **Servidor:** confirmar se o servidor doméstico continua utilizando Ubuntu Server 22.04 ou se houve alguma alteração.
- **Acesso externo:** verificar se existe domínio próprio ou se será necessário utilizar uma solução como Tailscale ou Cloudflare Tunnel futuramente.
- **Interface:** não definir agora. A API será desenvolvida de maneira independente da futura interface web ou Android.

Essas decisões não impedem o início do desenvolvimento local.

---

## 12. Instrução inicial para o Codex

Ao receber este documento, o agente deve:

1. Ler integralmente o handover.
2. Verificar o conteúdo atual do repositório e identificar se já existe alguma implementação.
3. Apresentar uma proposta objetiva para a Etapa 1.
4. Identificar eventuais decisões técnicas que precisam ser tomadas antes da implementação.
5. Começar pela estrutura inicial do backend, sem implementar funcionalidades além do escopo da Etapa 1.

**Objetivo imediato:** ter uma aplicação FastAPI mínima, organizada, testável e preparada para receber a integração com a OpenF1.

O GridWatch deve evoluir de maneira incremental, mantendo como princípio central uma aplicação simples, gratuita, confiável e fácil de manter.
