# Execução local com Docker Compose

Use Docker Engine com contêineres Linux e Docker Compose v2. Execute os comandos
na raiz do repositório. Confirme o acesso ao daemon com `docker info` e confira
`docker compose version`.

## Instalação e verificação

A porta padrão é 8000. Para escolher outra, defina `GRIDWATCH_PORT=8765` no
arquivo `.env` da raiz. Veja `.env.example`. Ajuste os exemplos de URL conforme a porta.

```bash
docker compose config --quiet
docker compose up -d --build
docker compose ps
docker compose logs --tail=50 scheduler
curl -fsS http://127.0.0.1:8000/api/v1/health
curl -fsS http://127.0.0.1:8000/api/v1/calendar/2026
```

Acesse [Swagger UI](http://127.0.0.1:8000/docs). Apenas o endereço local
127.0.0.1 publica a API. O agendador inicia a coleta da temporada atual assim
que sobe. A primeira execução precisa de internet. Antes da inicialização do
banco, o calendário pode retornar 503. Uma temporada sem registros retorna `[]`.

Os dois serviços usam o volume nomeado `data`. A API tem acesso somente para
leitura. O volume começa vazio e independe de `backend/data` no host. Para
importar uma instalação local, gere um arquivo com o Python do projeto:

```bash
mkdir -p backups
(cd backend && ../.venv/bin/python -m app.backup export) > backups/local.sqlite3
```

Confira se o comando terminou com sucesso e siga a seção de recuperação
usando `backup=backups/local.sqlite3`.

## Operação

O estado de saúde da API confirma a resposta de `/api/v1/health`. O do agendador
verifica se um ciclo terminou nos últimos 15 minutos. Um ciclo pode terminar
com falha externa registrada para nova tentativa. Confira os logs para saber
se a coleta teve sucesso. A política `unless-stopped` reinicia processos que
saem inesperadamente. Um estado `unhealthy` sozinho não reinicia o contêiner.

Para confirmar persistência, anote um GP já armazenado, execute os comandos
abaixo e confira o mesmo `meeting_key` depois da inicialização:

```bash
docker compose down
docker compose up -d
docker compose ps
curl -fsS http://127.0.0.1:8000/api/v1/calendar/2026
```

Mantenha o mesmo nome de projeto Compose. **Evite `docker compose down -v`**,
que remove o volume e seus dados. Para parar temporariamente, use
`docker compose stop`. Para retomar, use `docker compose start`.

## Backup

Com a API em execução, crie uma cópia SQLite consistente fora do volume.
O comando pode ser executado enquanto o agendador trabalha.

```bash
mkdir -p backups
backup="backups/gridwatch-$(date +%Y%m%d-%H%M%S).sqlite3"
docker compose exec -T api python -m app.backup export > "$backup.tmp" &&
  mv "$backup.tmp" "$backup"
```

Guarde uma cópia em outro dispositivo. Para atualizar a aplicação, faça o
backup, atualize o código e execute `docker compose up -d --build`. Verifique
novamente os serviços e os logs.

## Recuperação

A restauração substitui todo o banco, inclusive os prazos de sincronização.
Guarde uma cópia do estado atual antes de prosseguir. Escolha um arquivo de
confiança e ajuste o caminho abaixo. O programa verifica a integridade, as
chaves estrangeiras e a estrutura básica antes de abrir o destino para escrita.

```bash
backup=backups/gridwatch-AAAAMMDD-HHMMSS.sqlite3
test -s "$backup" &&
  docker compose stop &&
  docker compose run --rm --no-deps -T scheduler python -m app.backup restore < "$backup" &&
  docker compose up -d
```

Se a validação falhar, os serviços permanecem parados. Confira a mensagem e o
arquivo escolhido. Após restaurar, verifique a saúde e consulte uma temporada
conhecida. O bloqueio do agendador impede restauração simultânea à coleta.
