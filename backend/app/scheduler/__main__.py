import argparse
import asyncio
import logging
from contextlib import contextmanager
from datetime import UTC, datetime
from fcntl import LOCK_EX, LOCK_NB, flock
from pathlib import Path
from typing import Iterator

from apscheduler.schedulers.blocking import BlockingScheduler

from app.database.calendar import DEFAULT_DB
from app.scheduler.jobs import run_cycle


@contextmanager
def worker_lock(path: Path) -> Iterator[None]:
    path.parent.mkdir(parents=True, exist_ok=True)
    with Path(f"{path}.lock").open("a") as lock:
        try:
            flock(lock, LOCK_EX | LOCK_NB)
        except BlockingIOError as exc:
            raise SystemExit(f"Já existe um agendador para {path}") from exc
        yield


def tick(path: Path) -> None:
    asyncio.run(run_cycle(path))


def build_scheduler(path: Path) -> BlockingScheduler:
    scheduler = BlockingScheduler(timezone=UTC)
    scheduler.add_job(
        tick, "interval", minutes=5, args=[path], id="gridwatch",
        max_instances=1, coalesce=True, next_run_time=datetime.now(UTC),
        misfire_grace_time=300,
    )
    return scheduler


def main() -> None:
    parser = argparse.ArgumentParser(description="Atualizações automáticas do GridWatch")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    path = parser.parse_args().db.resolve()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    with worker_lock(path):
        scheduler = build_scheduler(path)
        try:
            scheduler.start()
        except KeyboardInterrupt:
            if scheduler.running:
                scheduler.shutdown()


if __name__ == "__main__":
    main()
