"""PDF 明細を Claude で構造化抽出するサービス。

金融機関ごとに様式が大きく異なるため、ルールベースのパーサではなく
Anthropic API に PDF をそのまま渡し、JSON スキーマに沿って抽出させる。
口座種別(銀行/クレカ/証券)に応じて抽出指示を切り替える。
"""
from __future__ import annotations

import base64
import json
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from ..config import get_settings
from ..models import AccountType

# Claude の料金(USD / 100万トークン)。概算コスト表示用。
# 参考値であり、請求は Anthropic Console を正とする。
_MODEL_PRICING = {
    "claude-opus-4-8": (5.0, 25.0),     # (input, output)
    "claude-opus-4-7": (15.0, 75.0),
    "claude-sonnet-4-6": (3.0, 15.0),
    "claude-haiku-4-5": (1.0, 5.0),
}
_DEFAULT_PRICING = (5.0, 25.0)


@dataclass
class ExtractedTransaction:
    date: date
    amount: Decimal  # 符号付き: 支出マイナス / 入金プラス
    description: str
    raw_text: str | None = None
    confidence: float | None = None


@dataclass
class ExtractedHolding:
    name: str
    ticker: str | None = None
    quantity: Decimal = Decimal(0)
    cost_basis: Decimal | None = None
    market_value: Decimal | None = None
    currency: str = "JPY"
    as_of: date | None = None


@dataclass
class ExtractionResult:
    transactions: list[ExtractedTransaction] = field(default_factory=list)
    holdings: list[ExtractedHolding] = field(default_factory=list)
    cost_usd: float | None = None


class ExtractionError(RuntimeError):
    pass


# Claude に渡す構造化出力ツール定義
_EXTRACT_TOOL = {
    "name": "record_statement",
    "description": "PDF 明細から抽出した取引と保有銘柄を記録する。",
    "input_schema": {
        "type": "object",
        "properties": {
            "transactions": {
                "type": "array",
                "description": "入出金・利用明細の各行。",
                "items": {
                    "type": "object",
                    "properties": {
                        "date": {
                            "type": "string",
                            "description": "取引日。ISO 形式 YYYY-MM-DD。",
                        },
                        "amount": {
                            "type": "number",
                            "description": (
                                "符号付き金額。支出・引き落とし・カード利用は負の値、"
                                "入金・返金・給与は正の値。通貨単位は使わず数値のみ。"
                            ),
                        },
                        "description": {
                            "type": "string",
                            "description": "摘要・利用先・相手先名など。",
                        },
                        "raw_text": {
                            "type": "string",
                            "description": "PDF 上の元の行テキスト(可能なら)。",
                        },
                        "confidence": {
                            "type": "number",
                            "description": "抽出の確信度 0.0-1.0。曖昧な行は低く。",
                        },
                    },
                    "required": ["date", "amount", "description"],
                },
            },
            "holdings": {
                "type": "array",
                "description": "証券口座の保有銘柄一覧(取引明細でなく残高報告の場合)。",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string", "description": "銘柄名。"},
                        "ticker": {"type": "string", "description": "ティッカー/証券コード。"},
                        "quantity": {"type": "number", "description": "保有数量。"},
                        "cost_basis": {"type": "number", "description": "取得価額合計。"},
                        "market_value": {"type": "number", "description": "評価額(時価)合計。"},
                        "currency": {"type": "string", "description": "通貨 (例 JPY, USD)。"},
                        "as_of": {"type": "string", "description": "基準日 YYYY-MM-DD。"},
                    },
                    "required": ["name"],
                },
            },
        },
        "required": ["transactions"],
    },
}


def _instructions(account_type: AccountType, default_currency: str) -> str:
    base = (
        "あなたは金融明細 PDF の読み取り専門家です。添付の PDF から取引情報を漏れなく"
        "正確に抽出し、record_statement ツールで構造化してください。\n"
        "- 金額の符号規約: 口座から出ていくお金(支出・引落・カード利用・買付)は負、"
        "入ってくるお金(入金・返金・配当・売却・給与)は正。\n"
        "- 日付は西暦 YYYY-MM-DD に正規化。和暦や月日のみの場合は明細の年から補完。\n"
        "- 小計・合計・繰越・残高表示の行は取引として登録しない。\n"
        "- 摘要はできるだけ原文を保ち、店名/相手先がわかるように。\n"
        f"- 通貨が読み取れない場合は {default_currency} とみなす。\n"
    )
    if account_type == AccountType.credit_card:
        base += (
            "これはクレジットカードの利用明細(ご利用代金請求明細書)です。\n"
            "- 「利用日」と「利用店名」と「利用金額」の行を 1 取引として抽出する。\n"
            "- 各利用はカード会社への支払いなので原則すべて負の金額(支出)。返金・キャンセルのみ正。\n"
            "- description は『利用店名』をそのまま使う(半角カナのままでよい)。\n"
            "- amount は『利用金額』を使う(『支払総額』『当月請求額』ではなく利用金額)。\n"
            "- 重要: ページ冒頭の『ご請求金額/お支払日/引落口座』や、末尾の『お支払予定表/"
            "リボのお支払予定/合計』などの集計・残高ブロックは取引として登録しない。\n"
        )
    elif account_type == AccountType.bank:
        base += (
            "これは銀行口座の入出金明細です。出金=負、入金=正。"
            "ATM 手数料や振込手数料も個別の取引として負で記録。"
            "残高列は取引として登録しない。\n"
        )
    elif account_type == AccountType.securities:
        base += (
            "これは証券口座の書類です。種類に応じて使い分ける。\n"
            "【取引履歴・取引報告書の場合】各行を transactions に記録する。\n"
            "- 多くの様式は『受渡金額(受取)』と『受渡金額(支払)』の 2 列に分かれている。"
            "受取列に金額があれば正(入ってくるお金)、支払列に金額があれば負(出ていくお金)。\n"
            "- 買付・購入・積立・株式投信購入は支払なので負。売却・解約・配当金・分配金は受取なので正。\n"
            "- 『入金』『自動入金』『自動出金(スイープ)』『単純入金』など口座間の資金移動も"
            "その行のとおり受取=正・支払=負で記録する(後段で振替として扱う)。\n"
            "- date は『受渡日』を使う。description は『取引区分』+『対象証券名』を結合する"
            "(例: 『国内株式配当金 三井物産』『株式投信購入（積立） eMAXIS Slim 米国株式』)。\n"
            "- 『預り金(MRF)残高』の列は残高なので金額として使わない。\n"
            "【保有残高報告(ポートフォリオ一覧)の場合】holdings に銘柄ごとの数量・取得額・評価額を記録。\n"
            "両方含む場合は両方記録してください。\n"
        )
    return base


def _to_decimal(value) -> Decimal | None:
    if value is None:
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def _to_date(value) -> date | None:
    if not value:
        return None
    if isinstance(value, date):
        return value
    s = str(value).strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def _estimate_cost(model: str, usage) -> float | None:
    if usage is None:
        return None
    in_price, out_price = _MODEL_PRICING.get(model, _DEFAULT_PRICING)
    in_tok = getattr(usage, "input_tokens", 0) or 0
    out_tok = getattr(usage, "output_tokens", 0) or 0
    return round(in_tok / 1_000_000 * in_price + out_tok / 1_000_000 * out_price, 4)


def extract_from_pdf(
    pdf_bytes: bytes,
    account_type: AccountType,
    default_currency: str = "JPY",
) -> ExtractionResult:
    """PDF バイト列から取引/保有を抽出する。

    ANTHROPIC_API_KEY 未設定や SDK 未インストールの場合は ExtractionError。
    """
    settings = get_settings()
    if not settings.anthropic_api_key:
        raise ExtractionError(
            "ANTHROPIC_API_KEY が設定されていません。PDF 抽出には API キーが必要です。"
        )

    try:
        import anthropic
    except ImportError as e:  # pragma: no cover
        raise ExtractionError("anthropic SDK がインストールされていません。") from e

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    model = settings.extractor_model
    pdf_b64 = base64.standard_b64encode(pdf_bytes).decode("ascii")

    try:
        message = client.messages.create(
            model=model,
            max_tokens=8192,
            tools=[_EXTRACT_TOOL],
            tool_choice={"type": "tool", "name": "record_statement"},
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "document",
                            "source": {
                                "type": "base64",
                                "media_type": "application/pdf",
                                "data": pdf_b64,
                            },
                        },
                        {
                            "type": "text",
                            "text": _instructions(account_type, default_currency),
                        },
                    ],
                }
            ],
        )
    except Exception as e:  # pragma: no cover - ネットワーク/API エラー
        raise ExtractionError(f"Anthropic API 呼び出しに失敗しました: {e}") from e

    tool_input = None
    for block in message.content:
        if getattr(block, "type", None) == "tool_use" and block.name == "record_statement":
            tool_input = block.input
            break

    if tool_input is None:
        raise ExtractionError("Claude から構造化結果を取得できませんでした。")

    return _parse_tool_input(tool_input, default_currency, _estimate_cost(model, message.usage))


def _parse_tool_input(
    data: dict, default_currency: str, cost_usd: float | None
) -> ExtractionResult:
    result = ExtractionResult(cost_usd=cost_usd)

    for row in data.get("transactions", []) or []:
        d = _to_date(row.get("date"))
        amt = _to_decimal(row.get("amount"))
        if d is None or amt is None:
            continue
        result.transactions.append(
            ExtractedTransaction(
                date=d,
                amount=amt,
                description=(row.get("description") or "").strip(),
                raw_text=row.get("raw_text"),
                confidence=row.get("confidence"),
            )
        )

    for row in data.get("holdings", []) or []:
        name = (row.get("name") or "").strip()
        if not name:
            continue
        result.holdings.append(
            ExtractedHolding(
                name=name,
                ticker=(row.get("ticker") or None),
                quantity=_to_decimal(row.get("quantity")) or Decimal(0),
                cost_basis=_to_decimal(row.get("cost_basis")),
                market_value=_to_decimal(row.get("market_value")),
                currency=(row.get("currency") or default_currency),
                as_of=_to_date(row.get("as_of")),
            )
        )

    return result


def parse_tool_input_for_test(data: dict, default_currency: str = "JPY") -> ExtractionResult:
    """API を呼ばずにパース部分だけ単体テストするためのヘルパ。"""
    return _parse_tool_input(data, default_currency, None)
