"""ルールベース分類のテスト。"""
from __future__ import annotations

from decimal import Decimal

from app.services.categorizer import (
    ensure_default_categories,
    guess_category_name,
)


def test_guess_known_keywords():
    assert guess_category_name("イオンモール 食料品", Decimal("-3000")) == "食費"
    assert guess_category_name("マクドナルド渋谷店", Decimal("-800")) == "外食"
    assert guess_category_name("給与振込 ABC株式会社", Decimal("250000")) == "給与"
    assert guess_category_name("JR東日本 モバイルSuica", Decimal("-1000")) == "交通費"
    assert guess_category_name("Netflix", Decimal("-1490")) == "娯楽・趣味"


def test_guess_unknown_returns_none():
    assert guess_category_name("謎の請求XYZ", Decimal("-100")) is None
    assert guess_category_name("", Decimal("-100")) is None


def test_ensure_default_categories_idempotent(db_session):
    cats1 = ensure_default_categories(db_session)
    db_session.commit()
    cats2 = ensure_default_categories(db_session)
    db_session.commit()
    # 2 回呼んでも重複生成しない
    assert set(cats1.keys()) == set(cats2.keys())
    assert "食費" in cats1
    assert cats1["給与"].is_income is True
    assert cats1["食費"].is_income is False
