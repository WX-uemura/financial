"use client";

import { useApi, yen } from "@/lib/api";
import { DashboardCashflow, DashboardNetWorth } from "@/lib/types";
import {
  CashflowBarChart,
  CategoryPieChart,
  NetWorthChart,
} from "@/components/Charts";

export default function DashboardPage() {
  const { data: cf, error: cfErr } = useApi<DashboardCashflow>(
    "/api/dashboard/cashflow?months=6"
  );
  const { data: nw, error: nwErr } = useApi<DashboardNetWorth>(
    "/api/dashboard/net-worth?months=12"
  );

  const current = cf?.months[cf.months.length - 1];

  return (
    <div>
      <h1 className="page-title">ダッシュボード</h1>

      {(cfErr || nwErr) && (
        <div className="card error">
          データの取得に失敗しました。バックエンドが起動しているか確認してください。
        </div>
      )}

      <div className="card">
        <h2>今月の収支</h2>
        {current ? (
          <div className="stat-row">
            <div className="stat">
              <div className="label">収入</div>
              <div className="value income">{yen(current.income)}</div>
            </div>
            <div className="stat">
              <div className="label">支出</div>
              <div className="value expense">{yen(current.expense)}</div>
            </div>
            <div className="stat">
              <div className="label">差額</div>
              <div
                className={`value ${Number(current.net) >= 0 ? "income" : "expense"}`}
              >
                {yen(current.net)}
              </div>
            </div>
            <div className="stat">
              <div className="label">純資産(最新)</div>
              <div className="value">
                {nw && nw.points.length > 0
                  ? yen(nw.points[nw.points.length - 1].net_worth)
                  : "—"}
              </div>
            </div>
          </div>
        ) : (
          <div className="empty">データがありません。PDFをインポートしてください。</div>
        )}
      </div>

      <div className="grid-2">
        <div className="card">
          <h2>月次収支(直近6か月)</h2>
          {cf ? <CashflowBarChart months={cf.months} /> : <div className="empty">読込中…</div>}
          <p className="muted" style={{ fontSize: 11, marginTop: 8 }}>
            ※「投資・振替」「内部振替」(NISA積立・口座間移動など)は二重計上を避けるため収支から除外しています。
          </p>
        </div>
        <div className="card">
          <h2>今月のカテゴリ別支出</h2>
          {cf ? (
            <CategoryPieChart data={cf.current_month_by_category} />
          ) : (
            <div className="empty">読込中…</div>
          )}
        </div>
      </div>

      <div className="card">
        <h2>資産推移(口座横断・直近12か月)</h2>
        {nw ? <NetWorthChart points={nw.points} /> : <div className="empty">読込中…</div>}
      </div>
    </div>
  );
}
