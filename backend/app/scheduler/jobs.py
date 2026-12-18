import asyncio
import logging
import sqlite3
from datetime import UTC, datetime, time, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from time import monotonic
from zoneinfo import ZoneInfo

import httpx

from app.collectors.openf1 import OpenF1Client, OpenF1Error
from app.database.scheduler import is_due, pending_sessions, retry, schedule, schedule_store
from app.services.calendar import sync_season
from app.services.results import sync_results

logger = logging.getLogger(__name__)
BRASILIA = ZoneInfo("America/Sao_Paulo")


def cooldown_until(header: str, now: datetime) -> datetime:
    minimum = now + timedelta(minutes=5)
    try:
        if header.isdecimal():
            return max(minimum, now + timedelta(seconds=int(header)))
        return max(minimum, parsedate_to_datetime(header))
    except (ValueError, TypeError, OverflowError):
        return minimum


class RequestPacer:
    """Espaça todas as requisições sequenciais do ciclo, inclusive as de pilotos."""

    def __init__(self) -> None:
        self.next_request = 0.0

    async def wait(self, request: httpx.Request) -> None:
        delay = self.next_request - monotonic()
        if delay > 0:
            await asyncio.sleep(delay)
        self.next_request = monotonic() + 2.1


async def update(
    path: Path, db: sqlite3.Connection, client: OpenF1Client, now: datetime
) -> None:
    local = now.astimezone(BRASILIA)
    calendar_task = f"calendar:{local.year}"
    if is_due(db, calendar_task, now):
        try:
            await sync_season(client, local.year, path)
        except (OpenF1Error, ValueError, sqlite3.Error):
            logger.exception("Falha no calendário. Nova tentativa em %s", retry(db, calendar_task, now))
        else:
            tomorrow = local.date() + timedelta(days=1)
            schedule(db, calendar_task, datetime.combine(tomorrow, time.min, BRASILIA))
            logger.info("Calendário de %s sincronizado", local.year)

    for key in pending_sessions(db, now):
        if not is_due(db, "openf1", now):
            break
        task = f"results:{key}"
        try:
            count = await sync_results(client, key, path)
        except (OpenF1Error, ValueError, sqlite3.Error):
            logger.exception("Falha na sessão %s. Nova tentativa em %s", key, retry(db, task, now))
            continue
        if count:
            with db:
                db.execute("DELETE FROM sync_schedule WHERE task = ?", (task,))
            logger.info("Sessão %s: %s resultados salvos", key, count)
        else:
            logger.info("Sessão %s sem resultados. Nova tentativa em %s", key, retry(db, task, now))


async def run_cycle(path: Path) -> None:
    with schedule_store(path) as db:
        now = datetime.now(UTC)
        if not is_due(db, "openf1", now):
            return

        async def check_limit(response: httpx.Response) -> None:
            if response.status_code == 429:
                delay = response.headers.get("Retry-After", "")
                due = cooldown_until(delay, datetime.now(UTC))
                schedule(db, "openf1", due)
                logger.warning("Limite da OpenF1 atingido. Pausa até %s", due)

        hooks = {"request": [RequestPacer().wait], "response": [check_limit]}
        async with httpx.AsyncClient(event_hooks=hooks) as http:
            await update(path, db, OpenF1Client(http), now)
