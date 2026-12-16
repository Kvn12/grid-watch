import logging
from datetime import UTC, datetime
from pathlib import Path

from app.collectors.openf1 import OpenF1Client, OpenF1Error
from app.database.calendar import read_meeting, read_session
from app.database.results import save_results

logger = logging.getLogger(__name__)


async def sync_results(client: OpenF1Client, key: int, path: Path) -> int:
    session = read_session(path, key)
    if session is None:
        raise ValueError("Sessão desconhecida. Sincronize o calendário primeiro.")
    meeting = read_meeting(path, session["meeting_key"])
    if not meeting or meeting["is_cancelled"] or session["is_cancelled"]:
        raise ValueError("Evento ou sessão cancelada")
    if datetime.fromisoformat(session["date_end"]) > datetime.now(UTC):
        raise ValueError("A sessão ainda não terminou")
    results = await client.get_session_results(key)
    if not results:
        return 0
    try:
        drivers = await client.get_drivers(key)
        if any(d.meeting_key != session["meeting_key"] for d in drivers):
            raise OpenF1Error("Pilotos de outro evento")
    except OpenF1Error as exc:
        logger.warning("Sessão %s: identificação de pilotos indisponível: %s", key, exc)
        drivers = []
    save_results(path, key, results, drivers)
    return len(results)
