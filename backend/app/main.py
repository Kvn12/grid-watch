from fastapi import FastAPI

from app.api.routes import calendar, health

app = FastAPI(title="GridWatch", version="0.1.0")
app.include_router(health.router, prefix="/api/v1")
app.include_router(calendar.router, prefix="/api/v1")
