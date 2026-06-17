"""ルールベースのカテゴリ自動付与。

摘要(description)のキーワードからカテゴリを推定する。v2 で LLM 分類に拡張予定。

日本の金融機関の明細は表記揺れが激しい(半角カナ・全角英数・長音記号など)。
照合前に NFKC 正規化 + 長音/ハイフン除去 + 小文字化で正規化することで、
"ｷﾞﾖｳﾑｽ-ﾊﾟ-" や "楽天ＳＰ　ファミリーマート" のような明細にも当たるようにする。

カテゴリには 3 区分の性質を持たせる:
- is_income=True : 収入(給与・配当など)
- is_transfer=True : 口座間移動・投資積立など。家計の収支には算入しない(二重計上防止)
- どちらも False : 通常の支出
"""
from __future__ import annotations

import unicodedata

from sqlalchemy.orm import Session

from ..models import Category, Transaction

# 既定カテゴリ (name, is_income, is_transfer, color)
DEFAULT_CATEGORIES: list[tuple[str, bool, bool, str]] = [
    ("給与", True, False, "#2e7d32"),
    ("賞与", True, False, "#43a047"),
    ("配当・利子", True, False, "#66bb6a"),
    ("その他収入", True, False, "#81c784"),
    ("食費", False, False, "#ef5350"),
    ("外食", False, False, "#ff7043"),
    ("日用品", False, False, "#ffa726"),
    ("交通費", False, False, "#ffca28"),
    ("住居・光熱費", False, False, "#8d6e63"),
    ("通信費", False, False, "#26c6da"),
    ("娯楽・趣味", False, False, "#ab47bc"),
    ("交際費", False, False, "#ec407a"),
    ("医療・健康", False, False, "#26a69a"),
    ("教育", False, False, "#5c6bc0"),
    ("保険", False, False, "#78909c"),
    ("税・社会保険", False, False, "#546e7a"),
    ("手数料", False, False, "#bdbdbd"),
    # 振替系(収支に算入しない)
    ("投資・振替", False, True, "#42a5f5"),
    ("内部振替", False, True, "#90a4ae"),
    ("未分類", False, False, "#9e9e9e"),
]

# 照合時に無視する長音・ハイフン類(半角カナ明細の表記揺れ吸収)
_STRIP_CHARS = str.maketrans({c: None for c in "ー-‐－ｰ―"})


def normalize(text: str) -> str:
    """照合用に正規化する。NFKC → 小文字 → 長音/ハイフン除去 → 空白除去。"""
    if not text:
        return ""
    s = unicodedata.normalize("NFKC", text).lower()
    s = s.translate(_STRIP_CHARS)
    return s.replace(" ", "").replace("　", "")


# (キーワード群, カテゴリ名)。上から順に評価し最初に一致したものを採用。
# キーワードは人間が読める素の形で記述し、内部で normalize して照合する。
_RAW_RULES: list[tuple[tuple[str, ...], str]] = [
    # 収入
    (("配当", "分配金", "利息", "利子", "dividend", "interest"), "配当・利子"),
    (("給料", "給与", "salary", "payroll"), "給与"),
    (("賞与", "ボーナス", "bonus"), "賞与"),
    # 振替系(投資・内部移動)。チャージ系より先に交通系(suica)を見たいので順序注意。
    (("suica", "pasmo", "icoca"), "交通費"),
    (
        ("スイープ", "単純入金", "自動入金", "自動出金", "楽天キャッシュ", "ポイント交換",
         "クレジットカード決済", "入金", "出金", "振込", "振替", "チャージ"),
        "内部振替",
    ),
    (
        ("投信", "積立", "nisa", "買付", "投資信託", "購入", "解約", "株式", "楽天証券",
         "投資"),
        "投資・振替",
    ),
    # 外食
    (
        ("マクドナルド", "スターバックス", "starbucks", "すき家", "吉野家", "松屋",
         "レストラン", "居酒屋", "カフェ", "cafe", "restaurant", "ドトール", "サイゼ",
         "uber", "出前館", "焼肉", "ヤキニク", "ラーメン", "メンダテン", "物語コーポ",
         "ジョイフル", "ガスト", "ケンタッキー", "モスバーガー", "レインズ"),
        "外食",
    ),
    # 食費(スーパー・食料品)
    (
        ("スーパー", "業務スーパー", "ギヨウムスパ", "ハナマサ", "イオン", "ライフ",
         "マルエツ", "成城石井", "紀ノ国屋", "楽天マート", "アルプス", "食品", "青果",
         "鮮魚", "精肉"),
        "食費",
    ),
    # 日用品・ドラッグ・ホームセンター・量販店
    (
        ("ドンキ", "ドラッグ", "サンドラッグ", "マツモトキヨシ", "マツキヨ", "ウエルシア",
         "ツルハ", "スギ薬局", "薬局", "ロフト", "無印良品", "ニトリ", "ダイソー",
         "100円", "dcm", "ナフコ", "カインズ", "コーナン", "ホームセンター", "ヴィクトリア",
         "ヨドバシ", "ビックカメラ", "アマゾン", "amazon", "ファミリーマート", "ファミマ",
         "セブン", "ローソン", "ミニストップ", "セレオ"),
        "日用品",
    ),
    # 交通
    (
        ("jr", "メトロ", "鉄道", "バス", "タクシー", "タイムズ", "eneos", "出光",
         "シェル", "高速", "etc", "駐車", "新幹線", "ana", "jal", "航空", "空港",
         "nexco", "ケイセイ", "京成"),
        "交通費",
    ),
    # 住居・光熱
    (
        ("電気", "ガス", "水道", "東京電力", "東京ガス", "家賃", "管理費", "rent",
         "電力", "光熱"),
        "住居・光熱費",
    ),
    # 通信
    (
        ("ドコモ", "docomo", "softbank", "ソフトバンク", "楽天モバイル", "ahamo",
         "povo", "wifi", "インターネット", "プロバイダ", "ocn", "biglobe", "通信料"),
        "通信費",
    ),
    # 娯楽・趣味
    (
        ("netflix", "spotify", "google", "youtube", "hulu", "disney", "ゲーム",
         "steam", "nintendo", "playstation", "映画", "カラオケ", "温泉", "オンセン",
         "快活", "apple.com", "itunes", "シルクハット", "シルクハツト", "ゲーセン"),
        "娯楽・趣味",
    ),
    # 医療・健康
    (
        ("病院", "クリニック", "歯科", "整骨", "ジム", "gym", "フィットネス", "hospital",
         "薬品", "ヤクヒン"),
        "医療・健康",
    ),
    # 教育
    (("学費", "授業料", "塾", "スクール", "書店", "ゼミ", "受講", "予備校", "クマザワ"), "教育"),
    # 保険
    (("保険", "insurance", "生命保険", "損保", "共済"), "保険"),
    # 税・社会保険
    (("国税", "都税", "市民税", "住民税", "年金", "健康保険", "tax"), "税・社会保険"),
    # 手数料
    (("手数料", "atm", "fee", "charge"), "手数料"),
]

# 起動時に正規化済みルールを構築
_RULES: list[tuple[tuple[str, ...], str]] = [
    (tuple(normalize(k) for k in kws), cat) for kws, cat in _RAW_RULES
]


def ensure_default_categories(db: Session) -> dict[str, Category]:
    """既定カテゴリを DB に用意し、名前→Category の辞書を返す。"""
    existing = {c.name: c for c in db.query(Category).all()}
    created = False
    for name, is_income, is_transfer, color in DEFAULT_CATEGORIES:
        cat = existing.get(name)
        if cat is None:
            cat = Category(name=name, is_income=is_income, is_transfer=is_transfer, color=color)
            db.add(cat)
            existing[name] = cat
            created = True
        elif cat.is_transfer != is_transfer:
            # 旧 DB の既定カテゴリに is_transfer を反映
            cat.is_transfer = is_transfer
            created = True
    if created:
        db.flush()
    return existing


def guess_category_name(description: str, amount=None) -> str | None:
    """摘要からカテゴリ名を推定。該当なしは None。"""
    text = normalize(description)
    if not text:
        return None
    for keywords, category in _RULES:
        for kw in keywords:
            if kw and kw in text:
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
