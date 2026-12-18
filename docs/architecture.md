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

## Etapa 4

As rotas em `app.api.routes.calendar` consultam o SQLite em modo somente leitura.
O FastAPI executa os handlers síncronos em threads de trabalho. Cada consulta
abre e fecha sua própria conexão. O identificador público corresponde à chave
da OpenF1 armazenada no banco. Consultas HTTP não disparam sincronização.

O serviço identifica GPs pela presença de `Grand Prix` em `meeting_name`,
sem distinguir maiúsculas de minúsculas. Essa convenção observada nos dados
de 2026 permite listar GPs antes da publicação das sessões. Se a fonte alterar
a nomenclatura, o filtro precisará de revisão. Outros eventos continuam
acessíveis diretamente pela chave.

O GP atual satisfaz `date_start <= agora < date_end`. O próximo é o primeiro
com `date_start > agora`, mesmo durante outro GP ou na temporada seguinte.
A seleção usa UTC e exclui cancelamentos confirmados. Os schemas de resposta
convertem início, fim e última atualização para `America/Sao_Paulo` com
`zoneinfo`, preservando as regras históricas do fuso.

A rota `/events` lista todos os eventos armazenados e aceita o filtro opcional
`year`. A rota `/events/next` aplica as mesmas regras temporais e de cancelamento
de `/calendar/next` a todos os tipos de evento. Assim, uma interface pode mostrar
o próximo teste de pré-temporada e o próximo GP separadamente. Quando as duas
respostas tiverem o mesmo `meeting_key`, a interface pode exibir um único cartão.

## Etapa 5

O comando `app.results` delega a coleta a `app.services.results`, que verifica
o encerramento da sessão em UTC e os cancelamentos locais antes da requisição.
O cliente consulta [session_result da OpenF1](https://openf1.org/docs/#session-result)
com a chave da sessão. A etapa de agendamento fica responsável pelas tentativas
automáticas futuras.

O schema `SessionResult` valida os campos comuns e aceita tempos escalares,
listas de três fases, diferenças em voltas e valores nulos conforme o campo.
A tabela `session_results` usa a chave composta `(session_key, driver_number)`,
uma referência a `sessions`, posição para ordenação e horário de gravação UTC.
O JSON original preserva dados adicionais sem expor campos desconhecidos na API.
A tabela é criada na primeira gravação bem-sucedida, inclusive em bancos anteriores.

A gravação é atômica. Uma lista vazia preserva os dados existentes. O serviço
rejeita identificadores incompatíveis, pilotos repetidos, ausência de primeiro
colocado e atualizações que omitam pilotos ou pontos anteriormente publicados.
O número de participantes varia entre sessões. Na primeira coleta, a presença
do líder não garante que a fonte já tenha publicado todos os pilotos. Uma nova
sincronização pode acrescentar pilotos e corrigir posições. A remoção de um
piloto já publicado exige revisão manual.

### Identificação dos pilotos por sessão

A coleta consulta [drivers da OpenF1](https://openf1.org/docs/#drivers) uma vez
por classificação não vazia. A lista de inscritos pode incluir pilotos ausentes
da classificação. Apenas os números com resultado na sessão recebem dados em
`session_drivers`, na mesma transação de `session_results`. A chave estrangeira
composta por `session_key` e `driver_number` preserva a equipe de cada sessão.

A leitura combina os resultados com os dados locais de cada piloto. Bancos
antigos sem a tabela de pilotos continuam legíveis. A próxima sincronização
com resultados cria a tabela. Campos nulos preservam dados anteriores.
Falhas na consulta dos pilotos, números duplicados ou chaves incompatíveis
geram um aviso e permitem salvar a classificação sem atualizar os pilotos.

## Etapa 6

O processo `python -m app.scheduler` usa APScheduler 3 em modo bloqueante.
Um único trabalho periódico executa o calendário e as classificações em sequência.
Com `max_instances=1` e `coalesce=True`, ciclos atrasados não geram uma fila de
execuções simultâneas. Um bloqueio exclusivo com `flock` no arquivo `.lock`
ao lado do banco impede dois agendadores locais para o mesmo caminho.
O sistema libera o bloqueio ao fechar o processo. O arquivo pode permanecer.

A tabela `sync_schedule` registra prazos em segundos Unix e contadores de falhas.
Reiniciar o processo preserva o próximo horário de coleta. Após sincronização
bem-sucedida, o calendário volta a ser elegível à meia-noite em Brasília.
Uma resposta válida sem eventos não apaga o histórico. Falhas são reagendadas
com espera exponencial de 30 minutos até 24 horas.

Cada ciclo considera até dez sessões elegíveis de todas as temporadas locais.
Novas sessões têm prioridade, da mais recente para a mais antiga. As demais
seguem o prazo da nova tentativa. A existência de resultados em SQLite encerra
a coleta automática da sessão, inclusive após importação manual. Uma primeira
classificação parcial ou sem pilotos identificados exige nova coleta manual.

O cliente HTTP do agendador espaça requisições por pelo menos 2,1 segundos
para respeitar os [limites gratuitos da OpenF1](https://openf1.org/).
HTTP 429 suspende as próximas consultas do agendador por pelo menos cinco
minutos e respeita prazos maiores em `Retry-After`. A pausa persiste no banco.
A execução contínua no servidor e o reinício automático ficam para a Etapa 7.

## Etapa 7A

O Compose na raiz constrói os dois serviços pelo mesmo Dockerfile em Python
3.12. Os processos usam UID e GID 10001. O contexto de build inclui apenas
a aplicação e as dependências de execução. A API lê o volume `data` em modo
somente leitura e o agendador tem permissão de escrita. A porta publicada
fica restrita ao loopback IPv4. O agendador não publica portas.

O arquivo de atividade é renovado após cada ciclo do agendador. A verificação
de saúde não consulta a OpenF1. O módulo `app.backup` usa a API de backup do
SQLite e transfere dados pela entrada ou saída padrão. A recuperação adquire
o mesmo bloqueio exclusivo do agendador. Veja [operação local](deployment.md).
