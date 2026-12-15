import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .chemistry.validator import RDKIT_AVAILABLE
from .config import BASE_DIR, settings
from .database import Base, SessionLocal, engine
from .routers import cases, chemistry, diagnostic, students, tutor
from .seed_data import seed_database
from .services.llm_client import llm_client


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get(f"{settings.API_PREFIX}/health")
def health_check():
    return {
        "status": "ok",
        "service": "ChemReverse Backend",
        "rdkit_available": RDKIT_AVAILABLE,
        "gemini_configured": llm_client.is_configured,
        "gemini_model": settings.GEMINI_MODEL,
        # Lets the operator confirm after a deploy that student data is persistent.
        "database_backend": engine.dialect.name,
        "database_persistent": engine.dialect.name != "sqlite"
        or not str(engine.url.database or "").startswith("/tmp"),
    }


app.include_router(students.router, prefix=settings.API_PREFIX)
app.include_router(diagnostic.router, prefix=settings.API_PREFIX)
app.include_router(cases.router, prefix=settings.API_PREFIX)
app.include_router(tutor.router, prefix=settings.API_PREFIX)
app.include_router(chemistry.router, prefix=settings.API_PREFIX)

# Single-port production mode: serve built React SPA if frontend/dist exists
_static_env = os.getenv("STATIC_DIR", "").strip()
STATIC_DIR = Path(_static_env) if _static_env else (BASE_DIR / "frontend" / "dist")
INDEX_HTML = STATIC_DIR / "index.html"

if INDEX_HTML.exists():
    assets_dir = STATIC_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/", include_in_schema=False)
    def serve_spa_root():
        return FileResponse(str(INDEX_HTML))

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa_fallback(full_path: str):
        candidate = STATIC_DIR / full_path
        if candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(INDEX_HTML))
