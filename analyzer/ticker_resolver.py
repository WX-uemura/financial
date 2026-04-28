"""企業名からティッカーシンボルを解決する。

ユーザーは日本語の企業名（"トヨタ自動車"）、ティッカー（"7203.T", "AAPL"）、
または英語社名（"Toyota Motor"）のいずれでも入力できる。
Claude に解決を委ねる（最新の上場情報まで含めて）。
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

import anthropic


@dataclass
class ResolvedTicker:
    ticker: str
    name: str
    exchange: str
    country: str


_TICKER_PATTERN = re.compile(r"^[A-Z0-9]{1,6}(\.[A-Z]{1,3})?$")


def resolve(query: str, client: anthropic.Anthropic) -> ResolvedTicker:
    """企業名・ティッカーを yfinance で使える形式に解決する。"""
    query = query.strip()

    # 既にティッカー形式ならそのまま返す（Claude を呼ばない）
    if _TICKER_PATTERN.match(query):
        return ResolvedTicker(ticker=query, name=query, exchange="", country="")

    schema = {
        "type": "object",
        "properties": {
            "ticker": {
                "type": "string",
                "description": "yfinance で使える形式のティッカー。日本株は '7203.T' のように .T を付ける。米国株は 'AAPL' のように接尾辞なし。",
            },
            "name": {"type": "string", "description": "正式な企業名"},
            "exchange": {"type": "string", "description": "上場市場（例: 東証プライム, NASDAQ）"},
            "country": {"type": "string", "description": "本社所在国（例: Japan, USA）"},
        },
        "required": ["ticker", "name", "exchange", "country"],
        "additionalProperties": False,
    }

    response = client.messages.create(
        model="claude-opus-4-7",
        max_tokens=1024,
        system=(
            "あなたは上場企業のティッカーシンボルを正確に特定する専門家です。"
            "ユーザーが入力した企業名から、yfinance で使えるティッカーシンボルを返してください。"
            "日本株は '.T' サフィックス（東証）、米国株はサフィックスなし、"
            "他市場は '.L'（ロンドン）、'.HK'（香港）等の標準サフィックスを使ってください。"
            "未上場・非公開企業の場合や特定できない場合は、ticker フィールドに 'UNKNOWN' を入れてください。"
        ),
        messages=[{"role": "user", "content": f"以下の企業のティッカーを教えてください: {query}"}],
        output_config={"format": {"type": "json_schema", "schema": schema}},
    )

    text = next(b.text for b in response.content if b.type == "text")
    data = json.loads(text)

    if data["ticker"] == "UNKNOWN":
        raise ValueError(
            f"'{query}' のティッカーを特定できませんでした。"
            "未上場、または企業名が曖昧な可能性があります。"
            "正式名称か、ティッカーシンボルを直接指定してください。"
        )

    return ResolvedTicker(**data)
