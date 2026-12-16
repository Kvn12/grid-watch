from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
async def health() -> dict[str, str]:
    """Verifica se a API está respondendo."""
    return {"status": "ok"}
