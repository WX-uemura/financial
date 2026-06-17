"""実際の楽天カード / 楽天証券 明細データに対する分類・集計の検証。

PDF から転記した実データを使い、抽出後パイプライン(カテゴリ付与・収支集計)が
妥当な結果を出すことを確認する。LLM 抽出そのもの(API 呼び出し)はここでは検証しない。
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.models import Account, AccountType, Category, Transaction
from app.services import dashboard as dash
from app.services.categorizer import (
    categorize_transaction,
    ensure_default_categories,
)

# 楽天カード 2026/06 請求明細(利用店名, 利用金額[正の数])。合計 = 244,746。
RAKUTEN_CARD_2026_06: list[tuple[str, int]] = [
    ("ﾄﾞﾝｷﾎ-ﾃﾊﾁｵｳｼﾞｴｷﾏ", 106), ("ｷﾞﾖｳﾑｽ-ﾊﾟ- ﾊﾁｵｳｼ", 2223), ("ﾅﾘﾀｸｳｺｳT3LCBｹｲｾｲ", 1500),
    ("楽天ＳＰ　阿蘇くまもと空港アプ", 1902), ("楽天ＳＰ　ファミリーマートアプ", 680), ("ｻﾝﾛ-ﾄﾞ ﾒﾝﾀﾞﾃﾝ", 678),
    ("楽天ＳＰ　ＤＣＭアプリ", 19435), ("楽天マート", 550), ("楽天ＳＰ　ナフコ　アプリ", 11002),
    ("楽天ＳＰ　サンドラッグダイレッ", 8787), ("GOOGLE GOOGLE ON", 1200), ("ﾂﾙｼｹﾞ", 3170),
    ("ｻﾝﾛ-ﾄﾞｼﾃｲﾃﾝ", 3134), ("楽天ＳＰ　ＮＥＸＣＯ西日本", 1496), ("ジョイフル　テーブル決済", 1173),
    ("ﾔｷﾆｸｷﾝｸﾞｸﾏﾓﾄｵﾋﾞﾔ", 7436), ("楽天ＳＰ　成田空港", 3834), ("ｼｮｳﾜﾔｸﾋﾝ ｶﾝﾀﾞﾎﾝﾃ", 110),
    ("楽天ＳＰ　レインズインターナショナル", 7436), ("楽天証券投信積立０．５％～", 33000), ("楽天キャッシュ　チャージ", 40214),
    ("ｷﾞﾖｳﾑｽ-ﾊﾟ- ﾊﾁｵｳｼ", 4105), ("ｷﾞﾖｳﾑｽ-ﾊﾟ- ﾊﾁｵｳｼ", 2209), ("ｺﾏﾂｷﾖｳｼﾕｳｼﾞﾖ ﾄｳｷ", 21000),
    ("楽天ＳＰ　スギ薬局　アプリ", 362), ("楽天ＳＰ　セレオ八王子北館アプ", 2750), ("楽天ＳＰ　セレオ八王子北館アプ", 8822),
    ("楽天ＳＰ　スーパーアルプスアプ", 1326), ("ｺｴﾄﾞｵﾝｾﾝ ｶｼﾊﾞ", 440), ("楽天ＳＰ　物語コーポレーション", 19660),
    ("ﾆｸﾉﾊﾅﾏｻ ﾊﾁｵｳｼﾞﾃﾝ", 3624), ("楽天ＳＰ　セレオ八王子北館アプ", 120), ("楽天ＳＰ　ヴィクトリアアプリ", 1223),
    ("ｷﾞﾖｳﾑｽ-ﾊﾟ- ﾊﾁｵｳｼ", 4104), ("楽天マート", 4085), ("ｼﾙｸﾊﾂﾄﾊﾁｵｳｼﾞ", 1000),
    ("ｸﾏｻﾞﾜｼﾖﾃﾝ ﾊﾁｵｳｼﾞ", 737), ("ｵ-ﾊﾟ ﾋﾞﾌﾞﾚ ｲｵﾝﾓ-", 220), ("ﾄﾞﾝｷﾎ-ﾃﾊﾁｵｳｼﾞｴｷﾏ", 200),
    ("楽天ＳＰ　快活クラブアプリ", 872), ("ﾄﾞﾝｷﾎ-ﾃﾊﾁｵｳｼﾞｴｷﾏ", 1551), ("楽天ＳＰ　楽天ペイ加盟店　アプ", 2650),
    ("楽天ＳＰ　セレオ八王子北館アプ", 1360), ("ｽ-ﾊﾟ-ｱﾙﾌﾟｽ", 1223), ("Ｓｕｉｃａチャージ（楽天ペイ）", 3000),
    ("ドコモご利用料金　　　　　０５", 38), ("楽天マート", 3581), ("楽天ＳＰ　すき家　アプリ", 600),
    ("楽天ＳＰ　楽天ペイ加盟店　アプ", 1000), ("楽天ＳＰ　ファミリーマートアプ", 559), ("楽天ＳＰ　ファミリーマートアプ", 767),
    ("楽天ＳＰ　吉野家", 2492),
]

CARD_TOTAL = 244_746
# 振替扱いになるべき行(投信積立 + 楽天キャッシュチャージ)
CARD_TRANSFER_TOTAL = 33_000 + 40_214


def test_card_total_matches_statement(db_session):
    """全 52 行の合計が請求額 244,746 と一致(符号は支出=負)。"""
    cats = ensure_default_categories(db_session)
    acc = Account(name="楽天カード", type=AccountType.credit_card)
    db_session.add(acc)
    db_session.flush()

    for name, amt in RAKUTEN_CARD_2026_06:
        t = Transaction(account_id=acc.id, date=date(2026, 5, 1), amount=Decimal(-amt), description=name)
        categorize_transaction(db_session, t, cats)
        db_session.add(t)
    db_session.commit()

    rows = db_session.query(Transaction).all()
    assert len(rows) == 52
    assert sum(Decimal(t.amount) for t in rows) == Decimal(-CARD_TOTAL)


def test_card_categorization_coverage(db_session):
    """主要な全国チェーンは分類され、ローカル/汎用のみ未分類で残る。"""
    cats = ensure_default_categories(db_session)
    acc = Account(name="楽天カード", type=AccountType.credit_card)
    db_session.add(acc)
    db_session.flush()

    transfer_ids = {c.id for c in cats.values() if c.is_transfer}
    categorized = 0
    transfer_sum = Decimal(0)
    for name, amt in RAKUTEN_CARD_2026_06:
        t = Transaction(account_id=acc.id, date=date(2026, 5, 1), amount=Decimal(-amt), description=name)
        categorize_transaction(db_session, t, cats)
        if t.category_id is not None:
            categorized += 1
        if t.category_id in transfer_ids:
            transfer_sum += amt
        db_session.add(t)
    db_session.commit()

    # 52 行中 90% 以上が自動分類されること
    assert categorized >= 47
    # 投信積立 + 楽天キャッシュチャージ が振替として捕捉される
    assert transfer_sum == Decimal(CARD_TRANSFER_TOTAL)


def test_securities_transaction_types(db_session):
    """証券取引履歴の代表的な行が正しいカテゴリ/符号になる。"""
    cats = ensure_default_categories(db_session)
    acc = Account(name="楽天証券", type=AccountType.securities)
    db_session.add(acc)
    db_session.flush()

    samples = [
        ("国内株式配当金 三井物産", Decimal("240"), "配当・利子", True, False),
        ("株式投信購入（積立） eMAXIS Slim 米国株式(S&P500)", Decimal("-20000"), "投資・振替", False, True),
        ("入金(楽天キャッシュご利用分)", Decimal("7000"), "内部振替", False, True),
        ("自動出金(スイープ)", Decimal("-6000"), "内部振替", False, True),
        ("株式投信解約 楽天・全米株式インデックス・ファンド", Decimal("155295"), "投資・振替", False, True),
    ]
    for desc, amt, expected_cat, is_income, is_transfer in samples:
        t = Transaction(account_id=acc.id, date=date(2026, 6, 1), amount=amt, description=desc)
        categorize_transaction(db_session, t, cats)
        cat = db_session.get(Category, t.category_id)
        assert cat is not None, f"未分類: {desc}"
        assert cat.name == expected_cat, f"{desc} -> {cat.name} (期待 {expected_cat})"
        assert cat.is_income is is_income
        assert cat.is_transfer is is_transfer


def test_cashflow_excludes_transfers(db_session):
    """振替・投資カテゴリは収支(income/expense)とカテゴリ内訳から除外される。"""
    cats = ensure_default_categories(db_session)
    acc = Account(name="メイン", type=AccountType.bank)
    db_session.add(acc)
    db_session.flush()

    today = date.today()
    db_session.add_all([
        Transaction(account_id=acc.id, date=today, amount=Decimal("300000"),
                    description="給与振込", category_id=cats["給与"].id),
        Transaction(account_id=acc.id, date=today, amount=Decimal("-10000"),
                    description="イオンで食料品", category_id=cats["食費"].id),
        Transaction(account_id=acc.id, date=today, amount=Decimal("-50000"),
                    description="NISA積立", category_id=cats["投資・振替"].id),
    ])
    db_session.commit()

    cf = dash.cashflow(db_session, months=1)
    m = cf.months[-1]
    assert m.income == Decimal("300000")
    # 投資・振替の 50,000 は支出に含めない
    assert m.expense == Decimal("10000")
    assert m.net == Decimal("290000")
    # カテゴリ内訳にも振替は出ない
    names = {c.category_name for c in cf.current_month_by_category}
    assert "投資・振替" not in names
    assert "食費" in names
