# 家計簿アプリ (budget-app)

クレジットカード・銀行・証券の **PDF 明細を取り込み**、家計をダッシュボードで可視化する
**セルフホスト型** の家計簿 Web アプリです。マネーフォワードのような自動連携の代わりに、
各金融機関からダウンロードした PDF をアップロードして使います。データはすべて手元
(ローカルの SQLite + PDF ファイル)に保存され、外部に送られるのは PDF 抽出時の
Claude API 呼び出しのみです。

## 特徴

- 📄 **PDF をそのまま取り込み** — 銀行/クレカ/証券の明細 PDF を Claude が読み取り、取引・保有銘柄を自動抽出。機関ごとの様式差を LLM が吸収するので、対応機関のロックインがありません。
- 📊 **ダッシュボード** — 月次収支、カテゴリ別支出(円グラフ)、口座横断の資産推移。
- 🏷️ **自動カテゴリ分類** — 摘要のキーワードから食費・交通費などを自動付与(ルールベース)。手動修正も可能。
- 🔁 **重複防止** — 同一 PDF は sha256 ハッシュで二重取り込みを検知。
- 🔒 **ローカル完結** — DB・PDF は手元に保存。`docker compose up` 一発で起動。

## 構成

```
budget-app/
├── backend/         # FastAPI (Python)
│   └── app/
│       ├── api/         # 口座/取引/カテゴリ/インポート/ダッシュボード のルータ
│       ├── models/      # SQLAlchemy モデル
│       ├── schemas/     # Pydantic スキーマ
│       └── services/    # pdf_extractor(Claude), categorizer, dashboard
├── frontend/        # Next.js (TypeScript) + Recharts
│   ├── app/             # ダッシュボード / 取引一覧 / インポート / 口座管理
│   ├── components/      # Nav, Charts
│   └── lib/             # API クライアント, 型
├── docker-compose.yml
└── .env.example
```

技術スタック: **FastAPI + SQLAlchemy + SQLite** / **Next.js + Recharts** / **Anthropic API (Claude)**

## クイックスタート (Docker)

```bash
cd budget-app
cp .env.example .env
# .env を編集して ANTHROPIC_API_KEY を設定
docker compose up --build
```

- フロントエンド: http://localhost:3000
- バックエンド API ドキュメント: http://localhost:8000/docs
- データ(DB・PDF)はホストの `./data/` に永続化されます。

## ローカル開発(Docker なし)

### バックエンド

```bash
cd backend
pip install -r requirements.txt
export ANTHROPIC_API_KEY="sk-ant-..."
uvicorn app.main:app --reload --port 8000
```

### フロントエンド

```bash
cd frontend
npm install
npm run dev   # http://localhost:3000 (/api/* は :8000 へプロキシ)
```

## 使い方

1. **口座管理** で口座(銀行/クレカ/証券)を登録。銀行・証券は「期首残高」に現在のおおよその残高を入れておくと資産推移が正確になります。
2. **PDFインポート** で口座を選び、明細 PDF をアップロード。Claude が解析し取引・保有銘柄を取り込みます(数十秒)。
3. **取引一覧** で内容を確認・カテゴリを修正。確信度の低い行には「要確認」が付きます。
4. **ダッシュボード** で月次収支・カテゴリ別支出・資産推移を確認。

## 環境変数

| 変数 | 説明 | 既定 |
|---|---|---|
| `ANTHROPIC_API_KEY` | PDF 抽出に必須 | (なし) |
| `BUDGET_EXTRACTOR_MODEL` | 抽出に使う Claude モデル | `claude-opus-4-8` |
| `APP_PASSWORD` | 設定すると BasicAuth を要求 | (なし=認証なし) |
| `BUDGET_DATA_DIR` | DB・PDF の保存先 | `~/.budget` (Docker は `/data`) |

## コスト目安

PDF 1 枚あたりの Claude API コストは概ね **$0.01〜$0.05**(明細の行数・モデルで変動)。
各インポートの概算コストは履歴に表示されます。コスト重視なら `BUDGET_EXTRACTOR_MODEL`
を `claude-sonnet-4-6` に切り替えてください。

## テスト

```bash
cd backend
pip install pytest httpx
pytest          # 抽出パース / カテゴリ分類 / ダッシュボード集計
```

## 設計上の判断

- **抽出は同期処理** — シングルユーザー前提のため、アップロード時に同期で抽出します(ジョブキューなし)。
- **スキーマ初期化は `create_all`** — 単一ファイル SQLite なので Alembic は使わず起動時にテーブル作成します。
- **金額は符号付き** — 支出はマイナス、入金・収入はプラスで統一。クレカ利用は支出として実支出に計上します。
- **振替・投資は収支から除外** — 「投資・振替」(NISA積立・投信購入など)と「内部振替」(口座間入金・スイープ・チャージ)カテゴリは、口座をまたいだ二重計上を避けるためダッシュボードの収支(収入/支出)とカテゴリ内訳から除外します。資産推移には反映されます。
- **明細表記の正規化** — 半角カナ・全角英数・長音記号を NFKC + 長音除去で正規化してからキーワード照合するため、`ｷﾞﾖｳﾑｽ-ﾊﾟ-` や `楽天ＳＰ　ファミリーマート` のような表記でも分類できます。

## 検証

楽天カード(ご利用代金請求明細書)と楽天証券(取引履歴)の実 PDF で抽出後パイプラインを検証しています。

- 楽天カード明細(52 件)の合計が請求額と一致することをテストで保証。
- ルールベース分類のカバレッジは実明細で約 90%(全国チェーンは分類、ローカル/汎用店のみ未分類)。
- 証券取引履歴の配当金=収入・購入/積立=投資振替・入出金/スイープ=内部振替への振り分けを検証。

```bash
cd backend && pytest tests/test_real_statements.py -v
```

## 今後の予定 (v2 以降)

- LLM によるカテゴリ自動分類(現在はルールベース)
- 予算設定とアラート
- 複数ユーザー / 家族共有
- 外貨建て資産の自動換算
- 保有銘柄の時価評価(投資分析ツールとの連携)

## 免責

本アプリは個人の家計管理を目的としています。PDF 抽出は LLM によるため誤りが含まれる可能性があります。重要な数値は元の明細とご確認ください。
