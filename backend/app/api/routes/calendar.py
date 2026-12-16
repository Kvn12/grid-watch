import logging
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query

from app.database.calendar import DEFAULT_DB, read_meeting, read_meetings, read_session, read_sessions
from app.database.results import read_results
from app.schemas.results import ClassifiedDriver
from app.schemas.calendar import Meeting, Session
from app.services.calendar import find_event, grand_prix_calendar

router = APIRouter(tags=["Calendário"])
Key = Annotated[int, Path(gt=0, le=2**63 - 1)]
logger = logging.getLogger(__name__)


def now_utc() -> datetime:
    return datetime.now(UTC)


@contextmanager
def calendar_access():
    try:
        yield
    except sqlite3.Error as exc:
        logger.warning("Falha ao consultar o calendário: %s", exc)
        raise HTTPException(503, "Calendário local indisponível") from exc


@router.get("/events", response_model=list[Meeting])
def events(year: Annotated[int | None, Query(ge=1000, le=9999)] = None):
    """Eventos em ordem cronológica, incluindo testes e cancelamentos."""
    with calendar_access():
        return read_meetings(DEFAULT_DB, year)


@router.get("/events/next", response_model=Meeting)
def next_event():
    """Próximo evento de qualquer tipo, incluindo testes de pré-temporada."""
    with calendar_access():
        event = find_event(DEFAULT_DB, now_utc(), upcoming=True, gp_only=False)
    if event is None:
        raise HTTPException(404, "Nenhum evento futuro disponível")
    return event


@router.get("/calendar/next", response_model=Meeting)
def next_gp():
    """Próximo GP entre todas as temporadas locais."""
    with calendar_access():
        event = find_event(DEFAULT_DB, now_utc(), upcoming=True)
    if event is None:
        raise HTTPException(404, "Nenhum GP futuro disponível")
    return event


@router.get("/calendar/current", response_model=Meeting)
def current_gp():
    """GP em andamento, incluindo os intervalos entre sessões."""
    with calendar_access():
        event = find_event(DEFAULT_DB, now_utc(), upcoming=False)
    if event is None:
        raise HTTPException(404, "Nenhum GP em andamento")
    return event


@router.get("/calendar/{year}", response_model=list[Meeting])
def season(year: Annotated[int, Path(ge=1000, le=9999)]):
    """Grandes Prêmios da temporada em ordem cronológica."""
    with calendar_access():
        return grand_prix_calendar(DEFAULT_DB, year)


@router.get("/meetings/{meeting_key}", response_model=Meeting)
def meeting(meeting_key: Key):
    """Detalhes de um evento pela chave da OpenF1."""
    with calendar_access():
        event = read_meeting(DEFAULT_DB, meeting_key)
    if event is None:
        raise HTTPException(404, "Evento não encontrado")
    return event


@router.get("/meetings/{meeting_key}/sessions", response_model=list[Session])
def sessions(meeting_key: Key):
    """Programação do evento em horário de Brasília."""
    with calendar_access():
        entries = read_sessions(DEFAULT_DB, meeting_key)
    if entries is None:
        raise HTTPException(404, "Evento não encontrado")
    return entries


@router.get("/sessions/{session_key}", response_model=Session)
def session(session_key: Key):
    """Detalhes de uma sessão pela chave da OpenF1."""
    with calendar_access():
        entry = read_session(DEFAULT_DB, session_key)
    if entry is None:
        raise HTTPException(404, "Sessão não encontrada")
    return entry


@router.get("/sessions/{session_key}/results", response_model=list[ClassifiedDriver])
def session_results(session_key: Key):
    """Classificação local por posição, com pilotos sem posição ao final."""
    with calendar_access():
        entries = read_results(DEFAULT_DB, session_key)
    if entries is None:
        raise HTTPException(404, "Sessão não encontrada")
    return entries
