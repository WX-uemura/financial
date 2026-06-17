"""データモデル定義。

家計簿の中核エンティティ:
- Account: 口座(銀行/クレカ/証券)
- Transaction: 取引明細
- Holding: 証券の保有銘柄スナップショット
- PdfImport: PDF インポート履歴
- Category: 支出/収入カテゴリ
"""
from __future__ import annotations

import enum
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base


class AccountType(str, enum.Enum):
    bank = "bank"
    credit_card = "credit_card"
    securities = "securities"


class ImportStatus(str, enum.Enum):
    pending = "pending"        # アップロード済み、抽出待ち
    processing = "processing"  # 抽出中
    completed = "completed"    # 抽出完了
    failed = "failed"          # 抽出失敗
    duplicate = "duplicate"    # 同一 PDF が既にある


class Account(Base):
    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    type: Mapped[AccountType] = mapped_column(Enum(AccountType), nullable=False)
    institution: Mapped[str | None] = mapped_column(String(120), nullable=True)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="JPY")
    # 手入力の現在残高(銀行/クレカ)。明細だけでは残高が確定しないため補助的に使う。
    opening_balance: Mapped[float] = mapped_column(Numeric(18, 2), nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    transactions: Mapped[list["Transaction"]] = relationship(
        back_populates="account", cascade="all, delete-orphan"
    )
    holdings: Mapped[list["Holding"]] = relationship(
        back_populates="account", cascade="all, delete-orphan"
    )
    imports: Mapped[list["PdfImport"]] = relationship(
        back_populates="account", cascade="all, delete-orphan"
    )


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    color: Mapped[str | None] = mapped_column(String(16), nullable=True)
    # 収入カテゴリか(給与、利子など)。False は支出。
    is_income: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # 振替・投資など家計の収支に算入しないカテゴリか(口座間移動の二重計上を防ぐ)。
    is_transfer: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    transactions: Mapped[list["Transaction"]] = relationship(back_populates="category")


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        # 同一口座・同一 PDF 内の重複取り込みをある程度防ぐ
        UniqueConstraint(
            "account_id", "date", "amount", "description", "source_import_id",
            name="uq_transaction_dedup",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    # 符号付き。支出はマイナス、収入(入金)はプラス。通貨は口座の currency。
    amount: Mapped[float] = mapped_column(Numeric(18, 2), nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # PDF 上の元テキスト(監査・再分類用)
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_import_id: Mapped[int | None] = mapped_column(
        ForeignKey("pdf_imports.id", ondelete="SET NULL"), nullable=True
    )
    # LLM 抽出の信頼度 (0-1)。低いものは UI で要確認表示。
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    # 手動で確認/修正済みか
    reviewed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    account: Mapped["Account"] = relationship(back_populates="transactions")
    category: Mapped["Category | None"] = relationship(back_populates="transactions")
    source_import: Mapped["PdfImport | None"] = relationship(back_populates="transactions")


class Holding(Base):
    """証券口座の保有銘柄スナップショット(取り込んだ明細時点)。"""

    __tablename__ = "holdings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    ticker: Mapped[str | None] = mapped_column(String(32), nullable=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    quantity: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False, default=0)
    cost_basis: Mapped[float | None] = mapped_column(Numeric(18, 2), nullable=True)
    market_value: Mapped[float | None] = mapped_column(Numeric(18, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="JPY")
    as_of: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    source_import_id: Mapped[int | None] = mapped_column(
        ForeignKey("pdf_imports.id", ondelete="SET NULL"), nullable=True
    )

    account: Mapped["Account"] = relationship(back_populates="holdings")


class PdfImport(Base):
    __tablename__ = "pdf_imports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    status: Mapped[ImportStatus] = mapped_column(
        Enum(ImportStatus), nullable=False, default=ImportStatus.pending
    )
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    # 抽出した取引件数
    transaction_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    holding_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # この抽出にかかった概算 API コスト(USD)
    llm_cost_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    account: Mapped["Account"] = relationship(back_populates="imports")
    transactions: Mapped[list["Transaction"]] = relationship(back_populates="source_import")
