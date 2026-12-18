import argparse
import asyncio
import logging
from datetime import UTC, datetime
from pathlib import Path
from time import time

from apscheduler.schedulers.blocking import BlockingScheduler

from app.database.calendar import DEFAULT_DB
from app.scheduler.jobs import run_cycle
from app.scheduler.lock import worker_lock


def healthy(path: Path) -> bool:
    try:
        return time() - Path(f"{path}.heartbeat").stat().st_mtime < 900
    except FileNotFoundError:
        return False


def tick(path: Path) -> None:
    asyncio.run(run_cycle(path))
    Path(f"{path}.heartbeat").touch()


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
    parser.add_argument("--health", action="store_true", help="Verifica o último ciclo")
    args = parser.parse_args()
    path = args.db.resolve()
    if args.health:
        raise SystemExit(0 if healthy(path) else 1)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    with worker_lock(path):
        Path(f"{path}.heartbeat").unlink(missing_ok=True)
        scheduler = build_scheduler(path)
        try:
            scheduler.start()
        except KeyboardInterrupt:
            if scheduler.running:
                scheduler.shutdown()


if __name__ == "__main__":
    main()
