"""エントリポイント: 企業名を受け取って投資分析レポートを出力する。

使い方:
    python -m analyzer.cli "トヨタ自動車"
    python -m analyzer.cli "AAPL"
    python -m analyzer.cli "ソニーグループ" --output reports/sony.md
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import anthropic

from analyzer import advisor, financial_data, research, ticker_resolver


def _ceo_name_from(snap: financial_data.FinancialSnapshot) -> str:
    """役員リストから CEO/社長を見つける。"""
    if not snap.officers:
        return ""
    keywords = ("CEO", "Chief Executive", "President", "社長", "代表取締役")
    for officer in snap.officers:
        title = officer.get("title", "") or ""
        if any(k in title for k in keywords):
            return officer.get("name", "") or ""
    return snap.officers[0].get("name", "") or ""


def _print_step(msg: str) -> None:
    print(f"[*] {msg}", file=sys.stderr, flush=True)


def run(query: str, output_path: Path | None = None) -> str:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise RuntimeError(
            "環境変数 ANTHROPIC_API_KEY が設定されていません。"
            "https://console.anthropic.com/ から API キーを取得して設定してください。"
        )

    client = anthropic.Anthropic()

    _print_step(f"'{query}' のティッカーを解決中...")
    resolved = ticker_resolver.resolve(query, client)
    _print_step(f"解決: {resolved.name} ({resolved.ticker}) — {resolved.exchange}, {resolved.country}")

    _print_step("財務データを取得中 (yfinance)...")
    snap = financial_data.fetch(resolved.ticker)
    fin_summary = financial_data.format_for_prompt(snap)

    ceo = _ceo_name_from(snap)
    _print_step(f"定性調査を実施中 (社長: {ceo or '不明'})...")
    research_summary = research.research(snap.name, ceo, client)

    _print_step("投資判断レポートを生成中...")
    report = advisor.analyze(snap.name, fin_summary, research_summary, client)

    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(report, encoding="utf-8")
        _print_step(f"レポートを保存しました: {output_path}")

    return report


def main() -> int:
    parser = argparse.ArgumentParser(
        description="企業名を入力して、投資判断の総合分析レポートを生成します。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "例:\n"
            "  python -m analyzer.cli トヨタ自動車\n"
            "  python -m analyzer.cli AAPL\n"
            "  python -m analyzer.cli ソニーグループ -o reports/sony.md\n"
        ),
    )
    parser.add_argument("company", help="企業名またはティッカーシンボル")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="レポートをファイルに保存（指定しない場合は標準出力）",
    )
    args = parser.parse_args()

    try:
        report = run(args.company, args.output)
    except (ValueError, RuntimeError) as e:
        print(f"エラー: {e}", file=sys.stderr)
        return 1

    if not args.output:
        print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
