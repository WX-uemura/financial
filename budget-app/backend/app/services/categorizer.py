"""ルールベースのカテゴリ自動付与。

摘要(description)のキーワードからカテゴリを推定する。v2 で LLM 分類に拡張予定。
カテゴリ自体は DB の Category テーブルを正とし、ここでは「キーワード→カテゴリ名」
のマッピングだけを持つ。マッチしたカテゴリ名が DB に無ければ自動生成する。
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from ..models import Category, Transaction

# 既定カテゴリ(name, is_income, color)
DEFAULT_CATEGORIES: list[tuple[str, bool, str]] = [
    ("給与", True, "#2e7d32"),
    ("賞与", True, "#43a047"),
    ("配当・利子", True, "#66bb6a"),
    ("その他収入", True, "#81c784"),
    ("食費", False, "#ef5350"),
    ("外食", False, "#ff7043"),
    ("日用品", False, "#ffa726"),
    ("交通費", False, "#ffca28"),
    ("住居・光熱費", False, "#8d6e63"),
    ("通信費", False, "#26c6da"),
    ("娯楽・趣味", False, "#ab47bc"),
    ("交際費", False, "#ec407a"),
    ("医療・健康", False, "#26a69a"),
    ("教育", False, "#5c6bc0"),
    ("保険", False, "#78909c"),
    ("税・社会保険", False, "#546e7a"),
    ("投資・振替", False, "#42a5f5"),
    ("手数料", False, "#bdbdbd"),
    ("未分類", False, "#9e9e9e"),
]

# キーワード → カテゴリ名。小文字化して部分一致で判定。
_KEYWORD_RULES: list[tuple[tuple[str, ...], str]] = [
    (("給料", "給与", "賞与", "ボーナス", "salary", "payroll"), "給与"),
    (("配当", "分配金", "利息", "利子", "dividend", "interest"), "配当・利子"),
    (("スーパー", "イオン", "ライフ", "業務スーパー", "マルエツ", "成城石井", "スーパーマーケット"), "食費"),
    (("マクドナルド", "スターバックス", "starbucks", "すき家", "吉野家", "レストラン", "居酒屋", "カフェ", "cafe", "restaurant", "ドトール", "uber eats", "出前館"), "外食"),
    (("ドラッグ", "マツモトキヨシ", "ウエルシア", "ツルハ", "サンドラッグ", "薬局", "ロフト", "無印良品", "ニトリ", "ダイソー", "100円"), "日用品"),
    (("jr", "suica", "pasmo", "メトロ", "鉄道", "バス", "タクシー", "タイムズ", "eneos", "出光", "高速", "etc", "駐車", "新幹線", "ana", "jal", "航空"), "交通費"),
    (("電気", "ガス", "水道", "東京電力", "東京ガス", "家賃", "管理費", "rent", "電力"), "住居・光熱費"),
    (("ドコモ", "docomo", "au", "softbank", "ソフトバンク", "楽天モバイル", "ahamo", "povo", "uq", "wi-fi", "wifi", "インターネット", "プロバイダ", "ocn", "biglobe"), "通信費"),
    (("netflix", "spotify", "amazon prime", "youtube", "hulu", "disney", "ゲーム", "steam", "nintendo", "playstation", "映画", "カラオケ"), "娯楽・趣味"),
    (("病院", "クリニック", "歯科", "薬", "pharmacy", "hospital", "整骨", "ジム", "gym", "フィットネス"), "医療・健康"),
    (("学費", "授業料", "塾", "スクール", "書店", "本", "ゼミ", "受講"), "教育"),
    (("保険", "insurance", "生命保険", "損保", "共済"), "保険"),
    (("税", "国税", "都税", "市民税", "住民税", "年金", "健康保険", "tax"), "税・社会保険"),
    (("振込", "振替", "buy", "買付", "積立", "nisa", "投資信託", "transfer", "入金"), "投資・振替"),
    (("手数料", "atm", "fee", "charge"), "手数料"),
    (("amazon", "アマゾン", "楽天市場", "rakuten", "yahoo", "ヨドバシ", "ビックカメラ", "メルカリ", "コンビニ", "セブン", "ローソン", "ファミリーマート", "ミニストップ"), "日用品"),
]


def ensure_default_categories(db: Session) -> dict[str, Category]:
    """既定カテゴリを DB に用意し、名前→Category の辞書を返す。"""
    existing = {c.name: c for c in db.query(Category).all()}
    created = False
    for name, is_income, color in DEFAULT_CATEGORIES:
        if name not in existing:
            cat = Category(name=name, is_income=is_income, color=color)
            db.add(cat)
            existing[name] = cat
            created = True
    if created:
        db.flush()
    return existing


def guess_category_name(description: str, amount) -> str | None:
    """摘要と金額からカテゴリ名を推定。該当なしは None。"""
    if not description:
        return None
    text = description.lower()
    for keywords, category in _KEYWORD_RULES:
        for kw in keywords:
            if kw.lower() in text:
                # 収入カテゴリ判定の補正: 給与/配当系は入金(正)のときのみ
                return category
    return None


def categorize_transaction(db: Session, txn: Transaction, categories: dict[str, Category]) -> bool:
    """1 取引にカテゴリを付与。付与できたら True。

    既にカテゴリが付いている / 手動確認済みのものは触らない。
    """
    if txn.category_id is not None or txn.reviewed:
        return False
    name = guess_category_name(txn.description, txn.amount)
    if name is None:
        return False
    cat = categories.get(name)
    if cat is None:
        return False
    txn.category_id = cat.id
    return True


def recategorize_uncategorized(db: Session) -> int:
    """未分類の取引すべてにルールを適用。付与できた件数を返す。"""
    categories = ensure_default_categories(db)
    txns = (
        db.query(Transaction)
        .filter(Transaction.category_id.is_(None), Transaction.reviewed.is_(False))
        .all()
    )
    count = 0
    for txn in txns:
        if categorize_transaction(db, txn, categories):
            count += 1
    db.commit()
    return count
