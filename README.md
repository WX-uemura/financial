# 企業投資分析ツール

企業名を入力すると、その企業の **業績・財務状況・社長のマインドセット・転職サイト評価** などを統合分析し、**投資すべきか** という観点でレポートを生成する CLI ツールです。

## できること

入力: 企業名（日本語/英語）またはティッカーシンボル
出力: 投資判断レポート（Markdown）

レポートに含まれる項目:

1. **エグゼクティブサマリー** — 投資推奨（強気買い/買い/中立/売り/強気売り）
2. **財務分析** — 業績トレンド、収益性、財務健全性、バリュエーション
3. **社長のマインドセット評価** — 経営判断の質、ビジョンの説得力、株主姿勢
4. **組織健全性** — 転職サイトの口コミから見える社員エンゲージメント・離職率・労働環境
5. **リスク要因** — 主要ダウンサイドリスク
6. **投資シナリオ** — 強気・弱気それぞれの条件
7. **結論** — 想定投資期間と適合する投資家プロファイル

## 仕組み

```
企業名
  ↓
[1] ティッカー解決 (Claude)
  ↓
[2] 財務データ取得 (yfinance) — 売上、利益、CF、PER/PBR/ROE/D/E、株価推移、役員リスト
  ↓
[3] 定性調査 (Claude + web_search) — 社長インタビュー、決算説明会発言、転職サイト口コミ、最近のニュース
  ↓
[4] 統合分析 (Claude Opus 4.7 + adaptive thinking) — 投資判断レポート生成
```

財務データは `yfinance` で取得する数値データ。質的情報（社長のマインドセット、社員口コミ）は Claude API の `web_search` ツールで実際に Web を検索して収集します。両者を Claude Opus 4.7 が統合し、投資判断レポートを書きます。

## セットアップ

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY="sk-ant-..."
```

API キーは [Anthropic Console](https://console.anthropic.com/) から取得します。

## 使い方

```bash
# 標準出力に表示
python -m analyzer.cli "トヨタ自動車"
python -m analyzer.cli "AAPL"
python -m analyzer.cli "ソニーグループ"

# ファイルに保存
python -m analyzer.cli "ファーストリテイリング" -o reports/fast_retailing.md
```

進捗は stderr に出るので、`-o` 指定なしの場合は `python -m analyzer.cli トヨタ > report.md` のようにレポートだけリダイレクトできます。

## ファイル構成

```
analyzer/
├── cli.py               # エントリポイント
├── ticker_resolver.py   # 企業名→ティッカー（Claude で解決）
├── financial_data.py    # yfinance ラッパー
├── research.py          # web_search で定性情報を収集
└── advisor.py           # 投資判断レポート生成
```

## コスト目安

1 銘柄あたり Claude API のコストはおおよそ:

- ティッカー解決: ごく僅か（< $0.01）
- 定性調査（web_search 数回 + adaptive thinking）: 約 $0.30 - $0.80
- 投資判断生成（adaptive thinking）: 約 $0.20 - $0.50

合計で **1 銘柄あたり概ね $0.5 - $1.5** 程度（クエリの複雑さで変動）。

## 制限事項

- yfinance がデータを提供していない銘柄（未上場、新興市場の一部）は分析できません
- 転職サイトの一部（OpenWork 等）はログイン必須のため、Web 検索で表示される範囲の情報に依存します
- 財務データの最新性は yfinance のデータ提供タイミングに依存します

## 免責事項

本ツールが生成するレポートは情報提供のみを目的とし、特定の有価証券の売買を推奨するものではありません。投資判断は読者自身の責任で行ってください。

## その他のツール

- [`security_digest/`](security_digest/) — セキュリティニュース定点観測・要約ツール
