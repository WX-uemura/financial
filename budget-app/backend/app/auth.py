"""最小限の認証。

APP_PASSWORD が設定されている場合のみ HTTP Basic 認証を要求する。
ローカル単独利用なら未設定(=認証なし)で動作する。
"""
from __future__ import annotations

import secrets

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from .config import get_settings

_basic = HTTPBasic(auto_error=False)


def require_auth(
    credentials: HTTPBasicCredentials | None = Depends(_basic),
) -> None:
    settings = get_settings()
    if not settings.app_password:
        return  # 認証無効

    if credentials is None or not secrets.compare_digest(
        credentials.password, settings.app_password
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="認証が必要です。",
            headers={"WWW-Authenticate": "Basic"},
        )
