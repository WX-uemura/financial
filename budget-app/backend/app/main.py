"""FastAPI エントリポイント。"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import accounts, categories, dashboard, imports, transactions
from .auth import require_auth
from .config import get_settings
from .database import SessionLocal, init_db
from .services.categorizer import ensure_default_categories


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    # 既定カテゴリを用意
    db = SessionLocal()
    try:
        ensure_default_categories(db)
        db.commit()
    finally:
        db.close()
    yield


settings = get_settings()

app = FastAPI(
    title="Budget App API",
    description="PDF 明細を取り込み、家計を可視化するセルフホスト家計簿アプリ。",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", tags=["meta"])
def health() -> dict[str, object]:
    return {
        "status": "ok",
        "auth_required": bool(settings.app_password),
        "extractor_model": settings.extractor_model,
        "anthropic_configured": bool(settings.anthropic_api_key),
    }


# 認証は各業務ルータに適用(health は除外)
_auth = [Depends(require_auth)]
app.include_router(accounts.router, dependencies=_auth)
app.include_router(transactions.router, dependencies=_auth)
app.include_router(categories.router, dependencies=_auth)
app.include_router(imports.router, dependencies=_auth)
app.include_router(dashboard.router, dependencies=_auth)
