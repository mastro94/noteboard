import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

import schemas.invite, schemas.tag, schemas.task  # noqa: F401  registra le tabelle prima di create_all
from routers.router import router
from services.db_service import Base, engine

Base.metadata.create_all(bind=engine)

app = FastAPI(title="noteboard-api")
app.add_middleware(  # serve solo in sviluppo (vite su :5173); in produzione FE e API hanno la stessa origine
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "http://localhost:5173").split(",")],
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.exception_handler(HTTPException)
async def _http_error(request, exc: HTTPException):
    return JSONResponse({"message": exc.detail}, status_code=exc.status_code)  # il FE legge `message`


app.include_router(router)

static = Path(os.environ.get("STATIC_DIR", Path(__file__).resolve().parent.parent / "FE" / "dist"))
if static.is_dir():  # build del FE servita dalla stessa app (routing a hash, nessun conflitto con le API)
    app.mount("/", StaticFiles(directory=static, html=True), name="fe")
