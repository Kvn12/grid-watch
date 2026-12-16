# GridWatch

API pessoal para acompanhar o calendário e os resultados da Fórmula 1.
A API consulta o calendário e a programação das sessões em SQLite.
O coletor da OpenF1 atualiza o banco pelo terminal.

## Instalação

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
