import logging
from datetime import datetime
from typing import Any

import httpx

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

    async def _get(self, resource: str, year: int) -> list[Record]:
        try:
            response = await self._client.get(
                f"{BASE_URL}/{resource}", params={"year": year}, timeout=self._timeout
            )
            response.raise_for_status()
            records = response.json()
            if not isinstance(records, list):
                raise ValueError("Esperada uma lista de registros")
            for record in records:
                _validate(record, resource, year)
            return records
        except (httpx.HTTPError, ValueError) as exc:
            status = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
            message = f"OpenF1 {resource} ({year}): {exc}"
            logger.warning(message)
            raise OpenF1Error(message, status) from exc
