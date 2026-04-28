"""定性調査: web_search で社長のマインドセット・転職サイト評価を集める。"""

from __future__ import annotations

import anthropic


def research(company_name: str, ceo_name: str, client: anthropic.Anthropic) -> str:
    """企業に関する定性情報を web_search で収集し、要約を返す。

    社長のマインドセットと、転職サイト・口コミからの組織健全性を中心に。
    """
    user_prompt = f"""以下の企業について、投資判断に役立つ定性情報を web_search で調べて、
構造化された要約を日本語で書いてください。

【調査対象】
企業名: {company_name}
社長/CEO: {ceo_name or "（不明 — 調査して特定すること）"}

【調査項目】
1. **社長のマインドセット**
   - 経営方針・経営哲学（インタビュー、決算説明会発言、株主総会発言から）
   - 中長期ビジョンと最近の戦略変更
   - 株主還元・ガバナンスへの姿勢
   - 過去の経歴と意思決定パターン

2. **転職サイト・社員口コミ（OpenWork, 転職会議, en転職, Glassdoor 等）**
   - 総合評価スコア
   - 社員の声から見える組織健全性: 残業・離職率・パワハラ・労働環境
   - 経営陣への評価
   - 成長機会・社員のモチベーション

3. **最近の重要ニュース（直近1年）**
   - 業績インパクトのあるイベント
   - 不祥事・訴訟・規制リスク
   - M&A、新規事業、リストラ等

4. **業界ポジションと競合比較**
   - 主要競合との相対的な強み・弱み
   - 市場シェア・成長性

各項目で出典 URL を引用してください。情報が見つからない項目は「情報なし」と明記してください。
推測ではなく、検索で得られた実情報のみを記載してください。
"""

    response = client.messages.create(
        model="claude-opus-4-7",
        max_tokens=16000,
        thinking={"type": "adaptive"},
        output_config={"effort": "high"},
        tools=[{"type": "web_search_20260209", "name": "web_search"}],
        messages=[{"role": "user", "content": user_prompt}],
    )

    # pause_turn 対応: server-side tool が iteration limit に達した場合は再送して継続
    messages = [{"role": "user", "content": user_prompt}]
    while response.stop_reason == "pause_turn":
        messages = [
            {"role": "user", "content": user_prompt},
            {"role": "assistant", "content": response.content},
        ]
        response = client.messages.create(
            model="claude-opus-4-7",
            max_tokens=16000,
            thinking={"type": "adaptive"},
            output_config={"effort": "high"},
            tools=[{"type": "web_search_20260209", "name": "web_search"}],
            messages=messages,
        )

    text_parts = [b.text for b in response.content if b.type == "text"]
    return "\n".join(text_parts)
