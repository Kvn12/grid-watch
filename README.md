# GridWatch

API pessoal para acompanhar o calendário e os resultados da Fórmula 1.
A Etapa 1 disponibiliza a verificação de saúde da aplicação e a documentação interativa.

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
