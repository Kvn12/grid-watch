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

## Etapa 3

O GridWatch usa SQLite pelo módulo `sqlite3` do Python. O volume de dados é
pequeno, com um único coletor e escritas esporádicas. Um arquivo local dispensa
um serviço adicional. Reavaliar PostgreSQL se houver vários escritores simultâneos.

- `app.calendar` oferece sincronização manual e leitura local em modo somente leitura.
- `app.services.calendar` obtém as duas respostas antes de iniciar a gravação.
- `app.database.calendar` cria as tabelas e grava a temporada em uma transação.
  Uma falha de integridade reverte as alterações da coleta inteira.

A chave de `seasons` é o ano. Cada evento em `meetings` referencia uma temporada,
e cada sessão em `sessions` referencia um evento. As chaves primárias
`meeting_key` e `session_key` da OpenF1 permitem atualizar registros sem duplicação.
O banco rejeita sessões órfãs e a aplicação impede reutilizar chaves entre temporadas.

O banco armazena datas em ISO 8601 com fuso UTC. `last_updated_at` registra a
última gravação de cada evento e sessão. Em `is_cancelled`, 1 indica cancelamento,
0 indica ausência de cancelamento e NULL significa informação indisponível.
Campos opcionais ausentes preservam valores anteriores. Registros omitidos
pela fonte permanecem no banco, inclusive quando a lista inteira vem vazia.
