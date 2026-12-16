# GridWatch

API pessoal para acompanhar o calendário e os resultados da Fórmula 1.
A API expõe a verificação de saúde. O coletor da OpenF1 já permite consultar
eventos e sessões pelo Python. O calendário já pode ser salvo em SQLite e consultado pelo terminal.
As rotas HTTP de calendário ficam para a Etapa 4.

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
