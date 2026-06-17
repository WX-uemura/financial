"""カテゴリ API。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Category
from ..schemas import CategoryCreate, CategoryOut
from ..services.categorizer import ensure_default_categories, recategorize_uncategorized

router = APIRouter(prefix="/api/categories", tags=["categories"])


@router.get("", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db)) -> list[Category]:
    ensure_default_categories(db)
    db.commit()
    return db.query(Category).order_by(Category.is_income.desc(), Category.id).all()


@router.post("", response_model=CategoryOut, status_code=201)
def create_category(payload: CategoryCreate, db: Session = Depends(get_db)) -> Category:
    if db.query(Category).filter(Category.name == payload.name).first():
        raise HTTPException(409, "同名のカテゴリが既に存在します。")
    cat = Category(**payload.model_dump())
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return cat


@router.delete("/{category_id}", status_code=204)
def delete_category(category_id: int, db: Session = Depends(get_db)) -> None:
    cat = db.get(Category, category_id)
    if cat is None:
        raise HTTPException(404, "カテゴリが見つかりません。")
    db.delete(cat)
    db.commit()


@router.post("/recategorize")
def recategorize(db: Session = Depends(get_db)) -> dict[str, int]:
    """未分類取引にルールベース分類を再適用。"""
    count = recategorize_uncategorized(db)
    return {"categorized": count}
