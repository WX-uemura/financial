"""ダッシュボード集計サービス。

- 収支サマリー: 月次の収入/支出/差額、当月カテゴリ別内訳
- 資産推移: 口座種別ごとの月末累積残高を口座横断で合算
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import Account, AccountType, Category, Holding, Transaction
from ..schemas.schemas import (
    CashflowMonth,
    CategoryBreakdown,
    DashboardCashflow,
    DashboardNetWorth,
    NetWorthPoint,
)


def _month_key(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def _recent_months(n: int) -> list[str]:
    today = date.today()
    months: list[str] = []
    y, m = today.year, today.month
    for _ in range(n):
        months.append(f"{y:04d}-{m:02d}")
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    return list(reversed(months))


def cashflow(db: Session, months: int = 6) -> DashboardCashflow:
    """直近 N か月の収支と当月のカテゴリ別支出内訳。"""
    month_keys = _recent_months(months)
    earliest = month_keys[0]

    income: dict[str, Decimal] = defaultdict(lambda: Decimal(0))
    expense: dict[str, Decimal] = defaultdict(lambda: Decimal(0))

    # 振替・投資カテゴリ(口座間移動など)は家計の収支に算入しない。
    # 例: 証券への積立入金やスイープ、クレカからの投信積立は二重計上になるため除外。
    transfer_cat_ids = {
        c.id for c in db.query(Category).filter(Category.is_transfer.is_(True)).all()
    }

    txns = (
        db.query(Transaction)
        .filter(func.strftime("%Y-%m", Transaction.date) >= earliest)
        .all()
    )
    for t in txns:
        mk = _month_key(t.date)
        if mk not in month_keys:
            continue
        if t.category_id in transfer_cat_ids:
            continue
        amt = Decimal(t.amount)
        if amt >= 0:
            income[mk] += amt
        else:
            expense[mk] += -amt

    cashflow_months = [
        CashflowMonth(
            month=mk,
            income=income[mk],
            expense=expense[mk],
            net=income[mk] - expense[mk],
        )
        for mk in month_keys
    ]

    # 当月のカテゴリ別支出内訳
    current = month_keys[-1]
    cat_totals: dict[int | None, Decimal] = defaultdict(lambda: Decimal(0))
    for t in txns:
        if _month_key(t.date) != current:
            continue
        if t.category_id in transfer_cat_ids:
            continue  # 振替・投資は支出内訳に含めない
        amt = Decimal(t.amount)
        if amt < 0:  # 支出のみ
            cat_totals[t.category_id] += -amt

    cat_map = {c.id: c for c in db.query(Category).all()}
    breakdown: list[CategoryBreakdown] = []
    for cat_id, total in sorted(cat_totals.items(), key=lambda kv: kv[1], reverse=True):
        if cat_id is None:
            breakdown.append(
                CategoryBreakdown(
                    category_id=None, category_name="未分類", amount=total, color="#9e9e9e"
                )
            )
        else:
            c = cat_map.get(cat_id)
            breakdown.append(
                CategoryBreakdown(
                    category_id=cat_id,
                    category_name=c.name if c else "不明",
                    amount=total,
                    color=c.color if c else None,
                )
            )

    return DashboardCashflow(
        months=cashflow_months, current_month_by_category=breakdown
    )


def net_worth(db: Session, months: int = 12) -> DashboardNetWorth:
    """口座横断の資産推移(月末スナップショット)。

    銀行/クレカは「期首残高 + その月末までの取引累計」、
    証券は as_of がその月以前の最新 holdings 評価額合計で近似する。
    """
    month_keys = _recent_months(months)

    accounts = db.query(Account).all()
    # 全種別を 0 で初期化しておく(該当口座が無い種別もキーを持たせる)
    by_type_open: dict[AccountType, Decimal] = {t: Decimal(0) for t in AccountType}
    for a in accounts:
        by_type_open[a.type] += Decimal(a.opening_balance or 0)

    # 取引を口座種別 × 月で集計
    txns = db.query(Transaction).join(Account).all()
    # 種別ごとの月別取引合計
    monthly_delta: dict[AccountType, dict[str, Decimal]] = {
        t: defaultdict(lambda: Decimal(0)) for t in AccountType
    }
    acc_type = {a.id: a.type for a in accounts}
    for t in txns:
        at = acc_type.get(t.account_id)
        if at is None:
            continue
        monthly_delta[at][_month_key(t.date)] += Decimal(t.amount)

    # 証券: 月ごとの最新 holdings 評価額合計
    holdings = db.query(Holding).all()
    sec_by_month: dict[str, Decimal] = {}
    # as_of の昇順で、各 as_of 時点のスナップショット合計を作る
    snapshots: dict[date, Decimal] = defaultdict(lambda: Decimal(0))
    for h in holdings:
        val = h.market_value if h.market_value is not None else h.cost_basis
        snapshots[h.as_of] += Decimal(val or 0)
    sorted_snap = sorted(snapshots.items())

    def securities_value_at(month_end: str) -> Decimal:
        # month_end "YYYY-MM" 以前で最も新しいスナップショットを採用
        latest = Decimal(0)
        for as_of, total in sorted_snap:
            if _month_key(as_of) <= month_end:
                latest = total
            else:
                break
        return latest

    points: list[NetWorthPoint] = []
    running: dict[AccountType, Decimal] = dict(by_type_open)
    # 期首より前の取引を初期累計に織り込む
    earliest = month_keys[0]
    for at in AccountType:
        for mk, delta in monthly_delta[at].items():
            if mk < earliest:
                running[at] += delta

    for mk in month_keys:
        for at in AccountType:
            running[at] += monthly_delta[at].get(mk, Decimal(0))
        bank = running[AccountType.bank]
        credit = running[AccountType.credit_card]  # 利用で負に振れる=未払
        securities = securities_value_at(mk)
        nw = bank + securities + credit
        points.append(
            NetWorthPoint(
                month=mk,
                bank=bank,
                securities=securities,
                credit_card=credit,
                net_worth=nw,
            )
        )

    return DashboardNetWorth(points=points)
