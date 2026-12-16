import logging
from datetime import datetime
from typing import Any

import httpx

from app.schemas.results import SessionDriver, SessionResult

logger = logging.getLogger(__name__)
BASE_URL = "https://api.openf1.org/v1"
Record = dict[str, Any]


class OpenF1Error(Exception):
    """Falha na consulta ou no formato da resposta da OpenF1."""

    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


def _validate(record: Record, resource: str, year: int) -> None:
    if not isinstance(record, dict) or record.get("year") != year:
        raise ValueError("Registro inválido ou de outra temporada")

    keys = ["meeting_key"]
    names = ["meeting_name"]
    if resource == "sessions":
        keys.append("session_key")
        names = ["session_name", "session_type"]

    for field in keys:
        if type(record.get(field)) is not int:
            raise ValueError(f"Identificador inválido em {field}")
    for field in names:
        if not isinstance(record.get(field), str) or not record[field].strip():
            raise ValueError(f"Nome inválido em {field}")
    for field in ("date_start", "date_end"):
        value = record.get(field)
        if not isinstance(value, str) or datetime.fromisoformat(value).tzinfo is None:
            raise ValueError(f"Data inválida ou sem fuso em {field}")
    if "is_cancelled" in record and not isinstance(record["is_cancelled"], bool):
        raise ValueError("Indicador de cancelamento inválido")


class OpenF1Client:
    """O chamador gerencia o ciclo de vida do cliente HTTP."""

    def __init__(self, client: httpx.AsyncClient, timeout: float = 10.0):
        self._client = client
        self._timeout = timeout

    async def get_meetings(self, year: int) -> list[Record]:
        return await self._get("meetings", year)

    async def get_sessions(self, year: int) -> list[Record]:
        return await self._get("sessions", year)

    async def get_session_results(self, session_key: int) -> list[Record]:
        return await self._get("session_result", session_key)

    async def get_drivers(self, session_key: int) -> list[SessionDriver]:
        records = await self._get("drivers", session_key)
        try:
            drivers = [SessionDriver.model_validate(row) for row in records]
            if any(driver.session_key != session_key for driver in drivers):
                raise ValueError("Piloto de outra sessão")
            if len({d.driver_number for d in drivers}) != len(drivers):
                raise ValueError("Número de piloto duplicado")
            return drivers
        except ValueError as exc:
            raise OpenF1Error(f"Pilotos inválidos na sessão {session_key}: {exc}") from exc

    async def _get(self, resource: str, key: int) -> list[Record]:
        results = resource == "session_result"
        parameter = "year" if resource in ("meetings", "sessions") else "session_key"
        try:
            response = await self._client.get(
                f"{BASE_URL}/{resource}", params={parameter: key}, timeout=self._timeout
            )
            response.raise_for_status()
            records = response.json()
            if not isinstance(records, list):
                raise ValueError("Esperada uma lista de registros")
            for record in records:
                if results:
                    result = SessionResult.model_validate(record)
                    if result.session_key != key:
                        raise ValueError("Resultado de outra sessão")
                elif parameter == "year":
                    _validate(record, resource, key)
            return records
        except (httpx.HTTPError, ValueError) as exc:
            status = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
            message = f"OpenF1 {resource} ({key}): {exc}"
            logger.warning(message)
            raise OpenF1Error(message, status) from exc
