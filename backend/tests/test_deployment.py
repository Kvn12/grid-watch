import os
import sqlite3
from datetime import UTC, datetime, timedelta
from io import BytesIO
from time import time
from unittest.mock import AsyncMock

import pytest

from app.backup import backup, restore
from app.database.calendar import read_season, save_season
from app.database.scheduler import is_due, schedule, schedule_store
from app.scheduler import __main__ as worker
from app.scheduler.lock import worker_lock


def test_snapshot_restores_data_and_schedule(tmp_path):
    original = tmp_path / "original.db"
    recovered = tmp_path / "recovered.db"
    event = {
        "year": 2026, "meeting_key": 1, "meeting_name": "Test GP",
        "date_start": "2026-03-06T00:00:00Z", "date_end": "2026-03-08T12:00:00Z",
    }
    save_season(original, 2026, [event], [])
    now = datetime.now(UTC)
    data = BytesIO()
    with schedule_store(original) as db:
        schedule(db, "calendar:2026", now + timedelta(hours=1))
        backup(original, data)
    data.seek(0)
    restore(recovered, data)
    assert read_season(original, 2026) == read_season(recovered, 2026)
    with schedule_store(recovered) as db:
        assert not is_due(db, "calendar:2026", now)


def test_restore_rejects_bad_input_and_active_scheduler(tmp_path):
    path = tmp_path / "local.db"
    save_season(path, 2026, [], [])
    before = path.read_bytes()
    with pytest.raises(sqlite3.DatabaseError):
        restore(path, BytesIO(b"invalid"))
    with worker_lock(path), pytest.raises(SystemExit):
        restore(path, BytesIO(before))
    assert path.read_bytes() == before


def test_worker_health_expires(tmp_path, monkeypatch):
    path = tmp_path / "local.db"
    monkeypatch.setattr(worker, "run_cycle", AsyncMock())
    assert not worker.healthy(path)
    worker.tick(path)
    assert worker.healthy(path)
    old = time() - 901
    os.utime(f"{path}.heartbeat", (old, old))
    assert not worker.healthy(path)
