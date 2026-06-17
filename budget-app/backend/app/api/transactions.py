"""取引 API。一覧(検索/フィルタ)・編集・削除。"""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Transaction
from ..schemas import TransactionOut, TransactionUpdate

router = APIRouter(prefix="/api/transactions", tags=["transactions"])


@router.get("", response_model=list[TransactionOut])
def list_transactions(
    db: Session = Depends(get_db),
    account_id: int | None = None,
    category_id: int | None = None,
    uncategorized: bool = False,
    date_from: date | None = None,
    date_to: date | None = None,
    q: str | None = Query(None, description="摘要の部分一致検索"),
    limit: int = Query(200, le=2000),
    offset: int = 0,
) -> list[Transaction]:
    query = db.query(Transaction)
    if account_id is not None:
        query = query.filter(Transaction.account_id == account_id)
    if category_id is not None:
        query = query.filter(Transaction.category_id == category_id)
    if uncategorized:
        query = query.filter(Transaction.category_id.is_(None))
    if date_from is not None:
        query = query.filter(Transaction.date >= date_from)
    if date_to is not None:
        query = query.filter(Transaction.date <= date_to)
    if q:
        query = query.filter(func.lower(Transaction.description).like(f"%{q.lower()}%"))
    return (
        query.order_by(Transaction.date.desc(), Transaction.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.patch("/{txn_id}", response_model=TransactionOut)
def update_transaction(
    txn_id: int, payload: TransactionUpdate, db: Session = Depends(get_db)
) -> Transaction:
    txn = db.get(Transaction, txn_id)
    if txn is None:
        raise HTTPException(404, "取引が見つかりません。")
    data = payload.model_dump(exclude_unset=True)
    # 手動編集時は reviewed を自動で立てる(明示指定が無ければ)
    if "reviewed" not in data and data:
        data["reviewed"] = True
    for key, value in data.items():
        setattr(txn, key, value)
    db.commit()
    db.refresh(txn)
    return txn


@router.delete("/{txn_id}", status_code=204)
def delete_transaction(txn_id: int, db: Session = Depends(get_db)) -> None:
    txn = db.get(Transaction, txn_id)
    if txn is None:
        raise HTTPException(404, "取引が見つかりません。")
    db.delete(txn)
    db.commit()
