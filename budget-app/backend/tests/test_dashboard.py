"""ダッシュボード集計のテスト。"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.models import Account, AccountType, Holding, Transaction
from app.services import dashboard as dash
from app.services.categorizer import ensure_default_categories


def _seed(db):
    ensure_default_categories(db)
    bank = Account(name="楽天銀行", type=AccountType.bank, opening_balance=Decimal("100000"))
    card = Account(name="楽天カード", type=AccountType.credit_card)
    sec = Account(name="楽天証券", type=AccountType.securities)
    db.add_all([bank, card, sec])
    db.flush()

    today = date.today()
    cur = f"{today.year:04d}-{today.month:02d}"

    db.add_all(
        [
            Transaction(account_id=bank.id, date=today, amount=Decimal("250000"), description="給与振込"),
            Transaction(account_id=bank.id, date=today, amount=Decimal("-50000"), description="家賃"),
            Transaction(account_id=card.id, date=today, amount=Decimal("-8000"), description="イオン"),
            Holding(account_id=sec.id, name="VOO", quantity=Decimal("10"), market_value=Decimal("500000"), as_of=today),
        ]
    )
    db.commit()
    return cur


def test_cashflow_current_month(db_session):
    cur = _seed(db_session)
    cf = dash.cashflow(db_session, months=3)
    months = {m.month: m for m in cf.months}
    assert cur in months
    m = months[cur]
    assert m.income == Decimal("250000")
    assert m.expense == Decimal("58000")  # 50000 + 8000
    assert m.net == Decimal("192000")
    # カテゴリ別内訳に未分類か該当カテゴリが入る
    assert sum(c.amount for c in cf.current_month_by_category) == Decimal("58000")


def test_net_worth_with_only_some_account_types(db_session):
    # クレカ口座が無くても net_worth が落ちないこと(回帰テスト)
    ensure_default_categories(db_session)
    bank = Account(name="銀行", type=AccountType.bank, opening_balance=Decimal("50000"))
    db_session.add(bank)
    db_session.flush()
    db_session.add(
        Transaction(account_id=bank.id, date=date.today(), amount=Decimal("1000"), description="入金")
    )
    db_session.commit()
    nw = dash.net_worth(db_session, months=2)
    assert nw.points[-1].bank == Decimal("51000")
    assert nw.points[-1].credit_card == Decimal("0")
    assert nw.points[-1].securities == Decimal("0")


def test_net_worth(db_session):
    cur = _seed(db_session)
    nw = dash.net_worth(db_session, months=3)
    last = nw.points[-1]
    assert last.month == cur
    # bank = 100000 + 250000 - 50000 = 300000
    assert last.bank == Decimal("300000")
    # credit = -8000 (未払)
    assert last.credit_card == Decimal("-8000")
    # securities = 500000
    assert last.securities == Decimal("500000")
    # net = 300000 + 500000 - 8000 = 792000
    assert last.net_worth == Decimal("792000")
