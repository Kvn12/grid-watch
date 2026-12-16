from unittest.mock import AsyncMock

import httpx
import pytest

from app.api.routes import calendar
from app.collectors.openf1 import OpenF1Client, OpenF1Error
from app.database.calendar import save_season
from app.database.results import read_results, save_results
from app.main import app
from app.schemas.results import SessionDriver
from app.services.results import sync_results

pytestmark = pytest.mark.anyio

EVENT = {
    "meeting_key": 1279, "year": 2024, "meeting_name": "Australian Grand Prix",
    "date_start": "2024-03-01T00:00:00Z", "date_end": "2024-03-03T12:00:00Z",
}
SESSION = dict(EVENT, session_key=10, session_type="Race", session_name="Race")
WINNER = {
    "meeting_key": 1279, "session_key": 10, "driver_number": 63, "position": 1,
    "number_of_laps": 58, "duration": 4986.801, "gap_to_leader": 0,
    "dnf": False, "dns": False, "dsq": False,
}
SECOND = dict(WINNER, driver_number=16, position=2, gap_to_leader="+1 LAP")
OUT = dict(WINNER, driver_number=27, position=None, duration=None, gap_to_leader=None, dns=True)


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / "test.sqlite3"
    monkeypatch.setattr(calendar, "DEFAULT_DB", path)
    save_season(path, 2024, [EVENT], [SESSION])
    return path


DRIVER = {
    "session_key": 10, "meeting_key": 1279, "driver_number": 63,
    "full_name": "George RUSSELL", "name_acronym": "RUS", "team_name": "Mercedes",
}


async def collect(db, rows, drivers=None):
    def respond(request):
        if str(request.url) == "https://api.openf1.org/v1/drivers?session_key=10":
            assert rows
            if isinstance(drivers, httpx.Response):
                return drivers
            return httpx.Response(200, json=drivers or [])
        assert str(request.url) == "https://api.openf1.org/v1/session_result?session_key=10"
        return httpx.Response(200, json=rows)

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
        return await sync_results(OpenF1Client(http), 10, db)


@pytest.mark.parametrize("name,kind,changes", [
    ("Practice 1", "Practice", dict(duration=80.267)),
    ("Qualifying", "Qualifying", dict(duration=[79.5, 78.9, 78.5], gap_to_leader=[0, 0, 0])),
    ("Sprint", "Race", dict(points=8, number_of_laps=19)),
    ("Race", "Race", dict(points=25)),
])
async def test_formats(db, name, kind, changes):
    session = dict(SESSION, session_name=name, session_type=kind)
    save_season(db, 2024, [EVENT], [session])
    row = dict(WINNER, **changes, extra_field="preservado")
    assert await collect(db, [row]) == 1
    assert read_results(db, 10) == [row]


async def test_corrections_and_incomplete_updates(db):
    await collect(db, [WINNER, SECOND])
    corrected = dict(SECOND, gap_to_leader="+2 LAPS", points=18)
    await collect(db, [WINNER, corrected])
    assert await collect(db, []) == 0
    for partial in ([WINNER], [WINNER, SECOND]):
        with pytest.raises(ValueError):
            await collect(db, partial)
    assert read_results(db, 10) == [WINNER, corrected]


@pytest.mark.parametrize("rows", [
    [dict(WINNER, session_key=999)], [dict(WINNER, duration=[1])],
    [dict(WINNER, driver_number=True)], [{"session_key": 10}], {"error": "invalid"},
])
async def test_invalid_payload(db, rows):
    with pytest.raises(OpenF1Error):
        await collect(db, rows)
    assert read_results(db, 10) == []


@pytest.mark.parametrize("rows", [[WINNER, WINNER], [SECOND], [dict(WINNER, meeting_key=1)]])
async def test_inconsistent_results(db, rows):
    with pytest.raises(ValueError):
        await collect(db, rows)
    assert read_results(db, 10) == []


async def test_ineligible_sessions_skip_http(db):
    client = AsyncMock()
    with pytest.raises(ValueError):
        await sync_results(client, 999, db)
    for event, session in [
        (EVENT, dict(SESSION, date_end="2099-01-01T10:00:00Z")),
        (EVENT, dict(SESSION, is_cancelled=True)),
        (dict(EVENT, is_cancelled=True), dict(SESSION, is_cancelled=False)),
    ]:
        save_season(db, 2024, [event], [session])
        with pytest.raises(ValueError):
            await sync_results(client, 10, db)
    client.get_session_results.assert_not_awaited()


async def test_results_api(db):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test/api/v1/sessions/"
    ) as http:
        assert (await http.get("99/results")).status_code == 404
        assert (await http.get("10/results")).json() == []
        save_results(db, 10, [OUT, SECOND, WINNER])
        response = await http.get("10/results")
        assert response.status_code == 200
        rows = response.json()
        assert [r["position"] for r in rows] == [1, 2, None]
        assert rows[1]["gap_to_leader"] == "+1 LAP"
        assert rows[2]["dns"] is True


async def test_driver_details_in_offline_results(db):
    await collect(db, [SECOND, WINNER], [dict(DRIVER, driver_number=99), DRIVER])
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as http:
        response = await http.get("/api/v1/sessions/10/results")
    first, second = response.json()
    assert first["full_name"] == "George RUSSELL"
    assert first["name_acronym"] == "RUS"
    assert first["team_name"] == "Mercedes"
    assert second["driver_number"] == 16
    assert second["full_name"] is None


@pytest.mark.parametrize("drivers", [
    [], httpx.Response(503), [dict(DRIVER, session_key=11)],
    [dict(DRIVER, meeting_key=1)], [DRIVER, DRIVER], [dict(DRIVER, full_name=1)],
])
async def test_driver_failures_preserve_names_and_allow_corrections(db, drivers):
    await collect(db, [WINNER], [DRIVER])
    await collect(db, [dict(WINNER, points=25)], drivers)
    row, = read_results(db, 10)
    assert row["team_name"] == "Mercedes"
    assert row["points"] == 25


async def test_driver_details_are_session_specific(db):
    await collect(db, [WINNER], [DRIVER])
    await collect(db, [WINNER], [dict(DRIVER, team_name=None, full_name="George Russell")])
    save_season(db, 2024, [EVENT], [dict(SESSION, session_key=11)])
    client = AsyncMock()
    client.get_session_results.return_value = [dict(WINNER, session_key=11)]
    client.get_drivers.return_value = [SessionDriver(**dict(DRIVER, session_key=11, team_name="Other"))]
    await sync_results(client, 11, db)
    first, = read_results(db, 10)
    assert first["full_name"] == "George Russell"
    assert first["team_name"] == "Mercedes"
    assert read_results(db, 11)[0]["team_name"] == "Other"
