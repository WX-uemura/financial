"""yfinance を使って財務データを取得する。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import yfinance as yf


@dataclass
class FinancialSnapshot:
    ticker: str
    name: str
    sector: str
    industry: str
    country: str
    currency: str
    summary: str

    market_cap: float | None
    employees: int | None

    # 指標
    per: float | None  # PER (Price to Earnings)
    pbr: float | None  # PBR (Price to Book)
    roe: float | None  # 自己資本利益率
    roa: float | None  # 総資産利益率
    profit_margin: float | None  # 純利益率
    operating_margin: float | None  # 営業利益率
    debt_to_equity: float | None  # 負債資本比率
    current_ratio: float | None  # 流動比率
    dividend_yield: float | None  # 配当利回り
    payout_ratio: float | None  # 配当性向
    revenue_growth: float | None  # 売上成長率
    earnings_growth: float | None  # 利益成長率
    free_cashflow: float | None  # フリーキャッシュフロー

    # 株価
    current_price: float | None
    fifty_two_week_high: float | None
    fifty_two_week_low: float | None
    beta: float | None

    # 時系列
    annual_revenue: dict[str, float] = field(default_factory=dict)
    annual_net_income: dict[str, float] = field(default_factory=dict)
    annual_operating_cashflow: dict[str, float] = field(default_factory=dict)
    annual_total_assets: dict[str, float] = field(default_factory=dict)
    annual_total_equity: dict[str, float] = field(default_factory=dict)

    # 役員情報
    officers: list[dict[str, Any]] = field(default_factory=list)


def _safe(value: Any) -> Any:
    """yfinance が返す NaN/欠損を None に正規化する。"""
    if value is None:
        return None
    try:
        if value != value:  # NaN チェック
            return None
    except TypeError:
        pass
    return value


def _series_to_dict(series_obj: Any, key: str) -> dict[str, float]:
    """yfinance の財務諸表 DataFrame から特定行を年度→値の dict に変換。"""
    if series_obj is None or series_obj.empty:
        return {}
    if key not in series_obj.index:
        return {}
    row = series_obj.loc[key]
    result = {}
    for date, value in row.items():
        if value is None or value != value:
            continue
        result[str(date.year) if hasattr(date, "year") else str(date)] = float(value)
    return result


def fetch(ticker: str) -> FinancialSnapshot:
    """yfinance から財務データを取得して FinancialSnapshot を作る。"""
    t = yf.Ticker(ticker)
    info = t.info

    if not info or info.get("regularMarketPrice") is None and info.get("currentPrice") is None:
        # データが取れない場合
        if not info.get("longName") and not info.get("shortName"):
            raise ValueError(
                f"ティッカー '{ticker}' のデータを取得できませんでした。"
                "ティッカーが正しいか、yfinance がサポートしている市場か確認してください。"
            )

    financials = t.financials
    cashflow = t.cashflow
    balance = t.balance_sheet

    return FinancialSnapshot(
        ticker=ticker,
        name=info.get("longName") or info.get("shortName") or ticker,
        sector=info.get("sector", "") or "",
        industry=info.get("industry", "") or "",
        country=info.get("country", "") or "",
        currency=info.get("currency", "") or "",
        summary=info.get("longBusinessSummary", "") or "",
        market_cap=_safe(info.get("marketCap")),
        employees=_safe(info.get("fullTimeEmployees")),
        per=_safe(info.get("trailingPE")),
        pbr=_safe(info.get("priceToBook")),
        roe=_safe(info.get("returnOnEquity")),
        roa=_safe(info.get("returnOnAssets")),
        profit_margin=_safe(info.get("profitMargins")),
        operating_margin=_safe(info.get("operatingMargins")),
        debt_to_equity=_safe(info.get("debtToEquity")),
        current_ratio=_safe(info.get("currentRatio")),
        dividend_yield=_safe(info.get("dividendYield")),
        payout_ratio=_safe(info.get("payoutRatio")),
        revenue_growth=_safe(info.get("revenueGrowth")),
        earnings_growth=_safe(info.get("earningsGrowth")),
        free_cashflow=_safe(info.get("freeCashflow")),
        current_price=_safe(info.get("currentPrice") or info.get("regularMarketPrice")),
        fifty_two_week_high=_safe(info.get("fiftyTwoWeekHigh")),
        fifty_two_week_low=_safe(info.get("fiftyTwoWeekLow")),
        beta=_safe(info.get("beta")),
        annual_revenue=_series_to_dict(financials, "Total Revenue"),
        annual_net_income=_series_to_dict(financials, "Net Income"),
        annual_operating_cashflow=_series_to_dict(cashflow, "Operating Cash Flow"),
        annual_total_assets=_series_to_dict(balance, "Total Assets"),
        annual_total_equity=_series_to_dict(balance, "Stockholders Equity"),
        officers=info.get("companyOfficers") or [],
    )


def format_for_prompt(snap: FinancialSnapshot) -> str:
    """Claude に渡すための整形済みテキストを作る。"""
    lines = []
    lines.append(f"# {snap.name} ({snap.ticker})")
    lines.append(f"セクター: {snap.sector} / 業種: {snap.industry}")
    lines.append(f"本社: {snap.country} / 通貨: {snap.currency}")
    if snap.employees:
        lines.append(f"従業員数: {snap.employees:,}")
    if snap.market_cap:
        lines.append(f"時価総額: {snap.market_cap:,.0f} {snap.currency}")
    lines.append("")

    if snap.summary:
        lines.append("## 事業概要")
        lines.append(snap.summary[:1500])
        lines.append("")

    lines.append("## 主要指標")

    def fmt_pct(v):
        return f"{v * 100:.2f}%" if v is not None else "N/A"

    def fmt_num(v):
        return f"{v:.2f}" if v is not None else "N/A"

    lines.append(f"- PER: {fmt_num(snap.per)}")
    lines.append(f"- PBR: {fmt_num(snap.pbr)}")
    lines.append(f"- ROE: {fmt_pct(snap.roe)}")
    lines.append(f"- ROA: {fmt_pct(snap.roa)}")
    lines.append(f"- 営業利益率: {fmt_pct(snap.operating_margin)}")
    lines.append(f"- 純利益率: {fmt_pct(snap.profit_margin)}")
    lines.append(f"- 負債資本比率 (D/E): {fmt_num(snap.debt_to_equity)}")
    lines.append(f"- 流動比率: {fmt_num(snap.current_ratio)}")
    lines.append(f"- 配当利回り: {fmt_pct(snap.dividend_yield)}")
    lines.append(f"- 配当性向: {fmt_pct(snap.payout_ratio)}")
    lines.append(f"- 売上成長率(YoY): {fmt_pct(snap.revenue_growth)}")
    lines.append(f"- 利益成長率(YoY): {fmt_pct(snap.earnings_growth)}")
    if snap.free_cashflow is not None:
        lines.append(f"- フリーキャッシュフロー: {snap.free_cashflow:,.0f} {snap.currency}")
    lines.append("")

    lines.append("## 株価")
    lines.append(f"- 現在値: {fmt_num(snap.current_price)} {snap.currency}")
    lines.append(f"- 52週高値: {fmt_num(snap.fifty_two_week_high)}")
    lines.append(f"- 52週安値: {fmt_num(snap.fifty_two_week_low)}")
    lines.append(f"- ベータ: {fmt_num(snap.beta)}")
    lines.append("")

    if snap.annual_revenue:
        lines.append("## 業績推移（年次）")
        years = sorted(snap.annual_revenue.keys(), reverse=True)
        for y in years[:5]:
            rev = snap.annual_revenue.get(y)
            ni = snap.annual_net_income.get(y)
            cf = snap.annual_operating_cashflow.get(y)
            parts = [f"{y}:"]
            if rev is not None:
                parts.append(f"売上 {rev:,.0f}")
            if ni is not None:
                parts.append(f"純利益 {ni:,.0f}")
            if cf is not None:
                parts.append(f"営業CF {cf:,.0f}")
            lines.append("- " + " / ".join(parts))
        lines.append("")

    if snap.officers:
        lines.append("## 役員")
        for officer in snap.officers[:5]:
            name = officer.get("name", "")
            title = officer.get("title", "")
            age = officer.get("age", "")
            lines.append(f"- {name} ({title})" + (f" age {age}" if age else ""))
        lines.append("")

    return "\n".join(lines)
