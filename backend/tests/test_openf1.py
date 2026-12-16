import httpx
import pytest

from app.collectors.openf1 import OpenF1Client, OpenF1Error

pytestmark = pytest.mark.anyio

COMMON = {
    "year": 2026,
    "meeting_key": 1304,
    "date_start": "2026-02-11T07:00:00+00:00",
    "is_cancelled": False,
}
MEETING = {
    **COMMON,
    "meeting_name": "Pre-Season Testing",
    "date_end": "2026-02-13T16:00:00+00:00",
    "country_name": "Bahrain",
}
SESSION = {
    **COMMON,
    "session_key": 11465,
    "session_type": "Practice",
    "session_name": "Day 1",
    "date_end": "2026-02-11T16:00:00+00:00",
}


@pytest.mark.parametrize("resource,record", [("meetings", MEETING), ("sessions", SESSION)])
async def test_season_query(resource, record):
    def respond(request):
        assert request.method == "GET"
        assert str(request.url) == f"https://api.openf1.org/v1/{resource}?year=2026"
        assert request.extensions["timeout"]["read"] == 10.0
        return httpx.Response(200, json=[record])

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
        client = OpenF1Client(http)
        query = client.get_meetings if resource == "meetings" else client.get_sessions
        assert await query(2026) == [record]


async def test_unpublished_season():
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json=[]))
    async with httpx.AsyncClient(transport=transport) as http:
        assert await OpenF1Client(http).get_meetings(2030) == []


@pytest.mark.parametrize("status", [429, 503])
async def test_http_failure(status):
    transport = httpx.MockTransport(lambda request: httpx.Response(status))
    async with httpx.AsyncClient(transport=transport) as http:
        with pytest.raises(OpenF1Error) as error:
            await OpenF1Client(http).get_sessions(2026)
        assert error.value.status_code == status


@pytest.mark.parametrize("failure", [httpx.ReadTimeout, httpx.ConnectError])
async def test_network_failure(failure):
    def respond(request):
        raise failure("offline")

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
        with pytest.raises(OpenF1Error) as error:
            await OpenF1Client(http).get_meetings(2026)
        assert isinstance(error.value.__cause__, failure)


@pytest.mark.parametrize("response", [
    httpx.Response(200, text="invalid"),
    httpx.Response(200, json={}),
    httpx.Response(200, json=[SESSION, None]),
    httpx.Response(200, json=[MEETING]),
    httpx.Response(200, json=[dict(SESSION, year=2025)]),
    httpx.Response(200, json=[dict(SESSION, date_end="2026-02-11T16:00:00")]),
    httpx.Response(200, json=[dict(SESSION, is_cancelled="false")]),
])
async def test_invalid_response(response):
    transport = httpx.MockTransport(lambda request: response)
    async with httpx.AsyncClient(transport=transport) as http:
        with pytest.raises(OpenF1Error):
            await OpenF1Client(http).get_sessions(2026)
