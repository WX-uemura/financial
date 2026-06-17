"""PDF 抽出のパース部分(API を呼ばない)のテスト。"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.services.pdf_extractor import parse_tool_input_for_test


def test_parses_transactions_with_signs():
    data = {
        "transactions": [
            {"date": "2026-05-01", "amount": -1200, "description": "コンビニ", "confidence": 0.95},
            {"date": "2026/05/03", "amount": 250000, "description": "給与振込"},
            {"date": "bad-date", "amount": -100, "description": "無視される"},
            {"date": "2026-05-05", "amount": None, "description": "金額なしで無視"},
        ]
    }
    result = parse_tool_input_for_test(data)
    assert len(result.transactions) == 2
    t0 = result.transactions[0]
    assert t0.date == date(2026, 5, 1)
    assert t0.amount == Decimal("-1200")
    assert t0.confidence == 0.95
    t1 = result.transactions[1]
    assert t1.date == date(2026, 5, 3)
    assert t1.amount == Decimal("250000")


def test_parses_holdings():
    data = {
        "transactions": [],
        "holdings": [
            {
                "name": "トヨタ自動車",
                "ticker": "7203",
                "quantity": 100,
                "cost_basis": 200000,
                "market_value": 280000,
                "currency": "JPY",
                "as_of": "2026-05-31",
            },
            {"name": "", "quantity": 5},  # 名前なしは無視
        ],
    }
    result = parse_tool_input_for_test(data)
    assert len(result.holdings) == 1
    h = result.holdings[0]
    assert h.name == "トヨタ自動車"
    assert h.ticker == "7203"
    assert h.quantity == Decimal("100")
    assert h.market_value == Decimal("280000")
    assert h.as_of == date(2026, 5, 31)
