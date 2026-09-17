#!/usr/bin/env python3
"""毎朝のセキュリティニュース定点観測用フィード取得スクリプト。

Security NEXT / ITmedia セキュリティ / Internet Watch の
直近更新記事を取得し、JSON (stdout) として出力する。
要約・重要度判断は行わない(呼び出し側の LLM に委ねる設計)。
"""
import argparse
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import feedparser

# Internet Watch は全体 RSS しかないため、タイトルに含まれる
# 以下のキーワードでセキュリティ関連記事らしきものを抽出する。
INTERNET_WATCH_KEYWORDS = [
    "セキュリティ", "脆弱性", "攻撃", "不正アクセス", "フィッシング",
    "漏えい", "漏洩", "マルウェア", "ランサムウェア", "サイバー",
    "情報流出", "個人情報", "侵入", "ゼロデイ", "パッチ", "CVE",
    "詐欺", "スパム", "認証情報", "情報セキュリティ",
]

SOURCES = [
    {
        "name": "Security NEXT",
        "url": "https://www.security-next.com/feed",
        "filter_keywords": None,
    },
    {
        "name": "ITmedia セキュリティ",
        "url": "https://rss.itmedia.co.jp/rss/2.0/security.xml",
        "filter_keywords": None,
    },
    {
        "name": "Internet Watch",
        "url": "https://internet.watch.impress.co.jp/data/rss/1.0/iw/feed.rdf",
        "filter_keywords": INTERNET_WATCH_KEYWORDS,
    },
]

TAG_RE = re.compile(r"<[^>]+>")


def strip_html(text: str) -> str:
    return TAG_RE.sub("", text or "").strip()


def entry_published(entry) -> datetime | None:
    for key in ("published", "updated", "pubDate", "dc_date"):
        value = entry.get(key)
        if not value:
            continue
        try:
            dt = parsedate_to_datetime(value)
        except (TypeError, ValueError):
            try:
                dt = datetime.fromisoformat(value)
            except ValueError:
                continue
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    return None


def matches_keywords(title: str, keywords: list[str] | None) -> bool:
    if not keywords:
        return True
    return any(keyword in title for keyword in keywords)


def fetch_source(source: dict, since: datetime) -> tuple[list[dict], str | None]:
    parsed = feedparser.parse(source["url"])
    if parsed.bozo and not parsed.entries:
        return [], f"{source['name']}: フィード取得に失敗しました ({parsed.bozo_exception})"

    items = []
    for entry in parsed.entries:
        title = strip_html(entry.get("title", ""))
        if not matches_keywords(title, source["filter_keywords"]):
            continue

        published = entry_published(entry)
        if published is not None and published < since:
            continue

        items.append({
            "source": source["name"],
            "title": title,
            "link": entry.get("link", ""),
            "published": published.isoformat() if published else None,
            "summary": strip_html(entry.get("summary", ""))[:300],
        })
    return items, None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--hours", type=int, default=30,
        help="直近何時間以内の記事を対象にするか(既定: 30時間)",
    )
    args = parser.parse_args()

    since = datetime.now(timezone.utc) - timedelta(hours=args.hours)

    all_items = []
    errors = []
    for source in SOURCES:
        items, error = fetch_source(source, since)
        all_items.extend(items)
        if error:
            errors.append(error)

    all_items.sort(key=lambda x: x["published"] or "", reverse=True)

    for error in errors:
        print(error, file=sys.stderr)

    print(json.dumps({"since": since.isoformat(), "articles": all_items}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
