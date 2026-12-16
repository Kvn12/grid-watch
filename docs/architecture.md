# Arquitetura do GridWatch

## Etapa 1

O backend usa Python 3.12, FastAPI e Uvicorn. O módulo `app.main` cria a
aplicação e registra o roteador de saúde com o prefixo comum `/api/v1`.
Assim, a rota relativa `/health` segue o contrato versionado da seção 6 do handover.

`GET /api/v1/health` verifica apenas se a aplicação responde. A resposta
HTTP 200 com `{"status":"ok"}` independe da disponibilidade de serviços externos.

## Etapa 2

O HTTPX passou a ser uma dependência de execução. O chamador abre e fecha
um único `httpx.AsyncClient` e o fornece ao `OpenF1Client`. Isso permite
reutilizar conexões e simular as respostas com `MockTransport` nos testes.

Cada consulta faz um GET por temporada com o parâmetro `year` em
[`meetings` ou `sessions`](https://openf1.org/docs/). O timeout padrão é de
10 segundos por operação de rede. Falhas de transporte, códigos HTTP de erro
e conteúdo inválido geram um aviso no log e uma exceção `OpenF1Error`.
O atributo `status_code` preserva o código de erros HTTP, inclusive 429.
O coletor não repete requisições automaticamente. O controle de frequência
e das novas tentativas ficará com o agendamento na Etapa 6.

O coletor aceita listas vazias e rejeita a resposta inteira se algum item
não tiver identificadores, ano, nomes ou datas com fuso válidos. Ele mantém
os campos originais para análise antes da modelagem do banco na Etapa 3.

### Observações da temporada de 2026

- `meeting_key` associa cada sessão ao evento. `session_key` identifica a sessão.
- A lista de eventos inclui testes de pré-temporada. Ambos os recursos
  apresentam `is_cancelled`, relevante para determinar o próximo GP.
- `session_type` agrupa Sprint e Race como Race, e Sprint Qualifying e
  Qualifying como Qualifying. A programação precisa também de `session_name`.
- Os valores de `date_start` e `date_end` observados já incluem o fuso.
  A conversão para Brasília ocorrerá na apresentação, sem somar `gmt_offset`.
