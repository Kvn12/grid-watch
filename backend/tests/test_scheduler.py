import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import httpx
import pytest

from app.database.calendar import save_season
from app.database.results import read_results
from app.database.scheduler import is_due, pending_sessions, retry, schedule_store
from app.scheduler import jobs
from app.scheduler.__main__ import build_scheduler, worker_lock

NOW = datetime(2024, 1, 4, 2, 30, tzinfo=UTC)
MEETING = {
    "year": 2024, "meeting_key": 1, "meeting_name": "Test Grand Prix",
    "date_start": "2024-01-01T10:00:00+00:00", "date_end": "2024-01-04T02:00:00+00:00",
}
SESSION = dict(MEETING, session_key=10, session_name="Race", session_type="Race")
RESULT = {
    "session_key": 10, "meeting_key": 1, "driver_number": 63, "position": 1,
    "duration": 111.0, "gap_to_leader": 0, "points": 25, "number_of_laps": 2,
    "dnf": False, "dns": False, "dsq": False,
}


@pytest.fixture
def client():
    mock = AsyncMock()
    mock.get_meetings.return_value = [MEETING]
    mock.get_sessions.return_value = [SESSION]
    mock.get_session_results.return_value = []
    mock.get_drivers.return_value = []
    return mock


@pytest.mark.anyio
async def test_calendar_local_midnight_and_result_retry_after_restart(tmp_path, client):
    path = tmp_path / "db"
    with schedule_store(path) as db:
        await jobs.update(path, db, client, NOW - timedelta(seconds=1))
        client.get_session_results.assert_not_awaited()
        await jobs.update(path, db, client, NOW)
        client.get_session_results.assert_awaited_once_with(10)
    with schedule_store(path) as db:
        await jobs.update(path, db, client, NOW + timedelta(minutes=29))
        client.get_meetings.assert_awaited_once_with(2024)
        assert client.get_session_results.await_count == 1
        client.get_session_results.return_value = [RESULT]
        await jobs.update(path, db, client, NOW + timedelta(minutes=30))
        assert client.get_meetings.await_count == 2
        assert read_results(path, 10) == [RESULT]
        await jobs.update(path, db, client, NOW + timedelta(days=1))
        assert client.get_session_results.await_count == 2
        client.get_drivers.assert_awaited_once_with(10)


def test_backoff_is_capped(tmp_path):
    with schedule_store(tmp_path / "db") as db:
        for minutes in [30, 60, 120, 240, 480, 960, 1440, 1440]:
            assert retry(db, "results:10", NOW) == NOW + timedelta(minutes=minutes)


def test_cancelled_future_and_backlog(tmp_path):
    path = tmp_path / "db"
    meetings = [MEETING, dict(MEETING, meeting_key=2, is_cancelled=True)]
    sessions = [
        dict(SESSION, session_key=1, meeting_key=2),
        dict(SESSION, session_key=2, is_cancelled=True),
        dict(SESSION, session_key=3, date_end="2024-01-05T00:00:00Z"),
    ]
    save_season(path, 2024, meetings, sessions)
    with schedule_store(path) as db:
        assert pending_sessions(db, NOW) == []
        save_season(path, 2024, meetings, [dict(SESSION, session_key=i) for i in range(10, 23)])
        assert len(pending_sessions(db, NOW)) == 10


@pytest.mark.anyio
async def test_failures_do_not_block_other_sessions(tmp_path, client):
    path = tmp_path / "db"
    save_season(path, 2024, [MEETING], [SESSION, dict(SESSION, session_key=11)])
    client.get_meetings.side_effect = jobs.OpenF1Error("offline")
    client.get_session_results.side_effect = [jobs.OpenF1Error("timeout"), []]
    with schedule_store(path) as db:
        await jobs.update(path, db, client, NOW)
        assert client.get_session_results.await_count == 2
        assert pending_sessions(db, NOW) == []
        assert not is_due(db, "calendar:2024", NOW)


@pytest.mark.anyio
async def test_rate_limit_stops_cycle_and_survives_restart(tmp_path, monkeypatch):
    path = tmp_path / "db"
    save_season(path, 2024, [MEETING], [SESSION])
    calls = []

    def respond(request):
        calls.append(request.url.path)
        return httpx.Response(429, headers={"Retry-After": "3600"})

    factory = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: factory(
        transport=httpx.MockTransport(respond), **kw
    ))
    await jobs.run_cycle(path)
    await jobs.run_cycle(path)
    assert calls == ["/v1/meetings"]
    with schedule_store(path) as db:
        assert not is_due(db, "openf1", datetime.now(UTC) + timedelta(minutes=50))


@pytest.mark.anyio
async def test_request_spacing(monkeypatch):
    sleep = AsyncMock()
    monkeypatch.setattr(asyncio, "sleep", sleep)
    monkeypatch.setattr(jobs, "monotonic", lambda: 0.0)
    pacer = jobs.RequestPacer()
    request = httpx.Request("GET", "https://example.org")
    await pacer.wait(request)
    sleep.assert_not_called()
    await pacer.wait(request)
    sleep.assert_awaited_once_with(2.1)


def test_worker_lock_and_job_options(tmp_path):
    path = tmp_path / "db"
    with worker_lock(path):
        with pytest.raises(SystemExit), worker_lock(path):
            pytest.fail("Segundo agendador iniciado")
    with worker_lock(path):
        job = build_scheduler(path).get_job("gridwatch")
        assert job.max_instances == 1
        assert job.coalesce
        assert job.trigger.interval == timedelta(minutes=5)


def test_retry_after_http_date_and_fallback():
    assert jobs.cooldown_until("Thu, 04 Jan 2024 03:30:00 GMT", NOW) == NOW + timedelta(hours=1)
    assert jobs.cooldown_until("", NOW) == NOW + timedelta(minutes=5)
