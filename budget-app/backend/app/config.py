"""アプリ設定。環境変数から読み込む。"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path


class Settings:
    """環境変数ベースの設定。

    シングルユーザー・セルフホスト前提なので最小限。
    """

    def __init__(self) -> None:
        # データ保存先。既定は ~/.budget
        data_dir = os.environ.get("BUDGET_DATA_DIR")
        self.data_dir: Path = (
            Path(data_dir).expanduser() if data_dir else Path.home() / ".budget"
        )
        self.pdf_dir: Path = self.data_dir / "pdfs"
        self.db_path: Path = self.data_dir / "budget.db"

        # Anthropic API
        self.anthropic_api_key: str | None = os.environ.get("ANTHROPIC_API_KEY")
        # PDF 抽出に使うモデル。精度重視なら opus、コスト重視なら sonnet。
        self.extractor_model: str = os.environ.get(
            "BUDGET_EXTRACTOR_MODEL", "claude-opus-4-8"
        )

        # 認証。設定されていればログイン必須、無ければ認証なし(ローカル前提)。
        self.app_password: str | None = os.environ.get("APP_PASSWORD") or None

        # CORS 許可オリジン(フロントエンドの URL)
        origins = os.environ.get(
            "BUDGET_CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
        )
        self.cors_origins: list[str] = [o.strip() for o in origins.split(",") if o.strip()]

        # 既定通貨
        self.base_currency: str = os.environ.get("BUDGET_BASE_CURRENCY", "JPY")

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.db_path}"

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.pdf_dir.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
