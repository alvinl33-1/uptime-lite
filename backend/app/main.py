from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from . import statuspage
from .db import engine, get_db

app = FastAPI(title="Uptime Lite")


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.get("/health/db")
def health_check_db():
    if engine is None:
        raise HTTPException(status_code=503, detail="DATABASE_URL is not set")
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        raise HTTPException(status_code=503, detail="Database not reachable")
    return {"status": "ok"}


@app.get("/status")
def get_status(db: Session = Depends(get_db)):
    data, cache_state = statuspage.get_status(db)
    return JSONResponse(
        content=data,
        headers={
            "X-Cache": cache_state,
            "Cache-Control": "public, max-age=10",
        },
    )
