# GridWatch

API pessoal para acompanhar o calendário e os resultados da Fórmula 1.
A API consulta o calendário, a programação e os resultados das sessões em SQLite.
O coletor da OpenF1 atualiza o banco pelo terminal.

## Docker Compose local

Com Docker Engine e Compose v2, execute na raiz:

```bash
docker compose up -d --build
docker compose ps
```

A [API local](http://127.0.0.1:8000/docs) e o agendador compartilham um volume
SQLite independente do banco do ambiente Python. Veja o [guia de execução local](docs/deployment.md)
para configurar a porta, verificar os serviços, atualizar, importar dados e restaurar backups.

## Instalação com Python

Com Python 3.12 e suporte a `venv`, execute na raiz do projeto em Bash:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements-dev.txt
```

## Execução local

Com o ambiente ativo, a partir da raiz:

```bash
cd backend
python -m uvicorn app.main:app --reload
```

Acesse o [Swagger UI](http://127.0.0.1:8000/docs), o [ReDoc](http://127.0.0.1:8000/redoc)
ou o [esquema OpenAPI](http://127.0.0.1:8000/openapi.json).

Em outro terminal, confira a resposta da API:

```bash
curl http://127.0.0.1:8000/api/v1/health
```

A resposta esperada é HTTP 200 com `{"status":"ok"}`. Para encerrar o servidor, pressione Ctrl+C.

## Testes

Em um novo terminal na raiz do projeto:

```bash
source .venv/bin/activate
cd backend
python -m pytest -v
```

Os testes rodam sem servidor externo e sem acesso à internet.

Consulte as [decisões de arquitetura](docs/architecture.md) e o [plano de desenvolvimento](HANDOVER.md).

## Calendário local

Com a `.venv` ativa, execute em `backend/` para buscar uma temporada na OpenF1
e criar ou atualizar `backend/data/gridwatch.sqlite3`:

```bash
python -m app.calendar sync 2026
```

Cada execução faz duas consultas externas. O resumo mostra os totais armazenados
após a sincronização. Repetir a operação atualiza registros pelo identificador.
Uma resposta vazia preserva o histórico local.

Para consultar a temporada sem internet, use o mesmo banco após a primeira coleta:

```bash
python -m app.calendar show 2026
```

A saída inclui testes de pré-temporada e eventos cancelados. Os horários desta
consulta técnica estão em UTC. Para usar outro arquivo, acrescente
`--db /caminho/calendario.sqlite3` aos dois comandos. Mantenha bancos personalizados
fora do controle de versão.

## API do calendário

Execute `python -m app.calendar sync 2026` com o banco padrão antes da primeira
consulta. Com o servidor iniciado, use o [Swagger UI](http://127.0.0.1:8000/docs)
ou consulte a temporada no terminal:

```bash
curl http://127.0.0.1:8000/api/v1/calendar/2026
curl http://127.0.0.1:8000/api/v1/calendar/next
curl http://127.0.0.1:8000/api/v1/events/next
```

Todas as rotas abaixo usam GET e o prefixo `/api/v1`. Os horários incluem
o deslocamento de Brasília (`America/Sao_Paulo`).

| Rota | Resposta |
| --- | --- |
| `/events` | Todos os eventos em ordem cronológica, incluindo testes e cancelamentos. Use `?year=2026` para filtrar por temporada |
| `/events/next` | Próximo evento de qualquer tipo, incluindo testes de pré-temporada |
| `/calendar/{year}` | GPs em ordem cronológica, incluindo cancelados e excluindo testes |
| `/calendar/current` | GP em andamento, inclusive entre sessões |
| `/calendar/next` | Primeiro GP futuro entre as temporadas armazenadas |
| `/meetings/{meeting_key}` | Detalhes do evento |
| `/meetings/{meeting_key}/sessions` | Sessões em ordem cronológica, incluindo canceladas |
| `/sessions/{session_key}` | Detalhes da sessão |

Use o `meeting_key` do calendário para consultar a programação e o `session_key`
da programação para consultar uma sessão. Verifique `is_cancelled` antes de
usar um horário. As rotas `current` e `next` ignoram eventos cancelados.

Uma temporada sem GPs ou um evento sem sessões retorna `[]`. A API responde
404 se o recurso individual, GP atual, próximo evento ou próximo GP não existir nos dados
locais, 422 para parâmetros inválidos e 503 se o banco estiver indisponível.

## Resultados das sessões

Com a `.venv` ativa, execute em `backend/`. Use uma `session_key` do calendário
local. O exemplo usa a corrida do GP da Austrália de 2026:

```bash
python -m app.calendar sync 2026
python -m app.results 11234
```

Se a temporada já estiver sincronizada, basta executar o segundo comando.
A coleta manual aceita apenas sessões encerradas de eventos não cancelados.
Ela consulta os resultados na OpenF1 e, quando há classificação, faz uma segunda
requisição para identificar os pilotos da sessão. Para atualizar uma classificação, repita o comando.
A opção `--db` permite usar o mesmo arquivo personalizado da coleta do calendário.

Com o servidor iniciado, consulte `GET /api/v1/sessions/{session_key}/results`:

```bash
curl http://127.0.0.1:8000/api/v1/sessions/11234/results
```

A API usa o banco padrão e retorna os pilotos por posição, com os sem posição
no fim. Uma sessão conhecida
sem resultados locais retorna `[]`. Uma chave desconhecida retorna 404.
A consulta HTTP não inicia coleta. Se a fonte ainda não tiver publicado os
resultados, repita a sincronização manual mais tarde.

Os tempos estão em segundos. Na classificação, `duration` e `gap_to_leader`
contêm três valores, um por fase, incluindo `null` quando não há tempo.
Nas corridas, a diferença também pode ser expressa em voltas, como `+1 LAP`.
Os indicadores `dnf`, `dns` e `dsq` indicam abandono, ausência na largada e
desclassificação, respectivamente. Pontos indisponíveis aparecem como `null`.

### Identificação dos pilotos

Cada resultado inclui os campos abaixo. Exemplo parcial da sessão 11234:

```json
{
  "driver_number": 63,
  "full_name": "George RUSSELL",
  "name_acronym": "RUS",
  "team_name": "Mercedes"
}
```

Os três campos de texto podem ser `null`. Para exibição, use o número do piloto
quando faltar o nome ou a sigla. Para preencher resultados antigos ou tentar
novamente após uma falha na identificação, repita `python -m app.results 11234`
com a chave da sessão desejada. A consulta pela API continua disponível offline.

## Atualizações automáticas

Em Linux, abra outro terminal na raiz do projeto. Mantenha o agendador em
execução junto com a API. Atualize as dependências ao instalar a Etapa 6:

```bash
source .venv/bin/activate
python -m pip install -r backend/requirements-dev.txt
cd backend
python -m app.scheduler
```

O agendador usa o mesmo banco padrão da API e pode criar o calendário do zero.
O Uvicorn não inicia o agendador. Para usar um banco separado, informe
`--db /caminho/calendario.sqlite3`. Para encerrar, pressione Ctrl+C.

- A primeira verificação ocorre ao iniciar e as seguintes a cada cinco minutos.
- A temporada atual é sincronizada uma vez por dia pelo horário de Brasília.
- O agendador consulta resultados a partir de 30 minutos após o fim previsto
  da sessão. Ele ignora cancelamentos e sessões com resultados locais.
- Falhas e respostas sem resultados geram novas tentativas após 30 minutos,
  uma hora, duas horas e assim por diante, até o máximo de 24 horas por intervalo.
- Os logs no terminal mostram atualizações, falhas e novas tentativas.

O agendador verifica todas as temporadas armazenadas. Se já houver classificação
local, use `python -m app.results CHAVE` para buscar correções ou preencher nomes
ausentes. Substitua `CHAVE` pelo número da sessão. Consultas manuais compartilham
a cota externa com o agendador e não passam pelo controle de frequência dele.
