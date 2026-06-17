"""API の入出力スキーマ (Pydantic)。"""
from __future__ import annotations

import datetime as dt
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from ..models import AccountType, ImportStatus


# ---- Account ----
class AccountCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    type: AccountType
    institution: str | None = None
    currency: str = "JPY"
    opening_balance: Decimal = Decimal(0)


class AccountUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=120)
    institution: str | None = None
    currency: str | None = None
    opening_balance: Decimal | None = None


class AccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    type: AccountType
    institution: str | None
    currency: str
    opening_balance: Decimal
    created_at: dt.datetime


# ---- Category ----
class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    parent_id: int | None = None
    color: str | None = None
    is_income: bool = False
    is_transfer: bool = False


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    parent_id: int | None
    color: str | None
    is_income: bool
    is_transfer: bool


# ---- Transaction ----
class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_id: int
    date: dt.date
    amount: Decimal
    description: str
    category_id: int | None
    raw_text: str | None
    source_import_id: int | None
    confidence: float | None
    reviewed: bool
    created_at: dt.datetime


class TransactionUpdate(BaseModel):
    date: dt.date | None = None
    amount: Decimal | None = None
    description: str | None = None
    category_id: int | None = None
    reviewed: bool | None = None


# ---- Holding ----
class HoldingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_id: int
    ticker: str | None
    name: str
    quantity: Decimal
    cost_basis: Decimal | None
    market_value: Decimal | None
    currency: str
    as_of: dt.date


# ---- Import ----
class ImportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_id: int
    filename: str
    sha256: str
    status: ImportStatus
    error: str | None
    transaction_count: int
    holding_count: int
    llm_cost_usd: float | None
    uploaded_at: dt.datetime


# ---- Dashboard ----
class CashflowMonth(BaseModel):
    month: str  # "YYYY-MM"
    income: Decimal
    expense: Decimal
    net: Decimal


class CategoryBreakdown(BaseModel):
    category_id: int | None
    category_name: str
    amount: Decimal
    color: str | None = None


class DashboardCashflow(BaseModel):
    months: list[CashflowMonth]
    current_month_by_category: list[CategoryBreakdown]


class NetWorthPoint(BaseModel):
    month: str  # "YYYY-MM"
    bank: Decimal
    securities: Decimal
    credit_card: Decimal  # 未払(負債) 通常マイナス
    net_worth: Decimal


class DashboardNetWorth(BaseModel):
    points: list[NetWorthPoint]
