# セキュリティニュース定点観測

以下のセキュリティ関連サイトの新着記事を取得し、日次で要約するためのツール。

- [Security NEXT](https://www.security-next.com/)
- [ITmedia セキュリティ](https://www.itmedia.co.jp/news/feature/security/)
- [INTERNET Watch セキュリティコラム](https://internet.watch.impress.co.jp/docs/column/security/)

## 仕組み

`fetch_news.py` が各サイトの RSS フィードを取得し、直近 N 時間以内の新着記事を
JSON で標準出力に返す。要約・重要度判断・トピック分類は行わない —
LLM (Claude) が JSON を読んで日本語の要約を作る設計。

- Security NEXT / ITmedia はセキュリティ専用 RSS を利用
- INTERNET Watch はサイト全体の RSS しか提供されていないため、
  タイトルに含まれるキーワード(「脆弱性」「サイバー」等)でフィルタしている

## セットアップ

```bash
pip install -r security_digest/requirements.txt
```

## 使い方

```bash
python security_digest/fetch_news.py                # 直近30時間分(既定)
python security_digest/fetch_news.py --hours 24
```

出力例:

```json
{
  "since": "2026-09-16T05:00:00+00:00",
  "articles": [
    {
      "source": "Security NEXT",
      "title": "○○社が不正アクセスを確認 - 顧客情報が流出した可能性",
      "link": "https://www.security-next.com/xxxxxx",
      "published": "2026-09-17T01:00:00+00:00",
      "summary": "..."
    }
  ]
}
```

## 毎朝の自動要約(Claude Code Remote の Routine)

このスクリプト自体はデータ取得のみを行う。毎朝の自動要約は
Claude Code Remote の Routine(スケジュールトリガー)で以下を実行させる想定:

1. `financial` リポジトリを clone (または既存セッションを利用)
2. `python security_digest/fetch_news.py` を実行し、JSON を取得
3. Claude が JSON を読み、セキュリティトピックとして日本語で要点整理
   (重複記事の統合、重大度の高い脆弱性・インシデントを優先)
4. プッシュ通知 / チャットで要約を届ける

Routine のプロンプト例:

```
financial リポジトリの security_digest/fetch_news.py を実行し、
出力された新着記事一覧を読んで、今日のセキュリティニュースを
日本語で要約してください。重複を統合し、重大なインシデント・脆弱性情報を
優先して整理し、要約が終わったらプッシュ通知で知らせてください。
```
