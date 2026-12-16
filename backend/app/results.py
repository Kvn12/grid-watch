import argparse
import asyncio
import sqlite3
from pathlib import Path

import httpx

from app.collectors.openf1 import OpenF1Client, OpenF1Error
from app.database.calendar import DEFAULT_DB
from app.services.results import sync_results


async def sync(key: int, path: Path) -> int:
    async with httpx.AsyncClient() as http:
        return await sync_results(OpenF1Client(http), key, path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Sincronizar resultados de uma sessão encerrada")
    parser.add_argument("session_key", type=int)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = parser.parse_args()
    try:
        count = asyncio.run(sync(args.session_key, args.db))
    except (OpenF1Error, sqlite3.Error, OSError, ValueError) as exc:
        parser.exit(1, f"Falha na sincronização: {exc}\n")
    if count:
        print(f"Sessão {args.session_key}: {count} resultados gravados")
    else:
        print("Resposta vazia. Resultados locais preservados.")


if __name__ == "__main__":
    main()
