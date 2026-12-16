# Arquitetura do GridWatch

## Etapa 1

O backend usa Python 3.12, FastAPI e Uvicorn. O módulo `app.main` cria a
aplicação e registra o roteador de saúde com o prefixo comum `/api/v1`.
Assim, a rota relativa `/health` segue o contrato versionado da seção 6 do handover.

`GET /api/v1/health` verifica apenas se a aplicação responde. A resposta
HTTP 200 com `{"status":"ok"}` independe da disponibilidade de serviços externos.

As dependências de execução ficam em `backend/requirements.txt`.
O arquivo `backend/requirements-dev.txt` inclui essas dependências e adiciona
Pytest e HTTPX para testar a aplicação em memória com o transporte ASGI do HTTPX.

A integração com a OpenF1 e a escolha do banco ficam para as etapas 2 e 3, respectivamente.
