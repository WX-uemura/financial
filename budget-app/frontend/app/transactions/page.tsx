"use client";

import { useMemo, useState } from "react";
import { mutate } from "swr";
import { api, useApi, yen } from "@/lib/api";
import { Account, Category, Transaction } from "@/lib/types";

export default function TransactionsPage() {
  const { data: accounts } = useApi<Account[]>("/api/accounts");
  const { data: categories } = useApi<Category[]>("/api/categories");

  const [accountId, setAccountId] = useState<string>("");
  const [q, setQ] = useState("");
  const [onlyUncat, setOnlyUncat] = useState(false);

  const query = useMemo(() => {
    const params = new URLSearchParams();
    if (accountId) params.set("account_id", accountId);
    if (q) params.set("q", q);
    if (onlyUncat) params.set("uncategorized", "true");
    params.set("limit", "500");
    return `/api/transactions?${params.toString()}`;
  }, [accountId, q, onlyUncat]);

  const { data: txns, isLoading } = useApi<Transaction[]>(query);

  async function setCategory(txn: Transaction, categoryId: number | null) {
    await api.patch(`/api/transactions/${txn.id}`, { category_id: categoryId });
    mutate(query);
  }

  async function recategorize() {
    await api.post("/api/categories/recategorize");
    mutate(query);
  }

  async function remove(id: number) {
    if (!confirm("この取引を削除しますか？")) return;
    await api.del(`/api/transactions/${id}`);
    mutate(query);
  }

  return (
    <div>
      <h1 className="page-title">取引一覧</h1>

      <div className="card">
        <div className="form-row">
          <select value={accountId} onChange={(e) => setAccountId(e.target.value)}>
            <option value="">すべての口座</option>
            {accounts?.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name}
              </option>
            ))}
          </select>
          <input
            placeholder="摘要で検索"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
          <label className="muted" style={{ display: "flex", gap: 6, alignItems: "center" }}>
            <input
              type="checkbox"
              checked={onlyUncat}
              onChange={(e) => setOnlyUncat(e.target.checked)}
              style={{ width: "auto" }}
            />
            未分類のみ
          </label>
          <button className="secondary" onClick={recategorize}>
            自動分類を再適用
          </button>
        </div>
      </div>

      <div className="card">
        {isLoading || !txns ? (
          <div className="empty">読込中…</div>
        ) : txns.length === 0 ? (
          <div className="empty">該当する取引がありません</div>
        ) : (
          <table>
            <thead>
              <tr>
                <th>日付</th>
                <th>摘要</th>
                <th>カテゴリ</th>
                <th className="num">金額</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {txns.map((t) => {
                const amount = Number(t.amount);
                const lowConf = t.confidence != null && t.confidence < 0.6;
                return (
                  <tr key={t.id}>
                    <td>{t.date}</td>
                    <td>
                      {t.description || <span className="muted">(摘要なし)</span>}
                      {lowConf && (
                        <span
                          className="badge"
                          style={{ background: "#fef3c7", color: "#92400e", marginLeft: 6 }}
                          title="抽出の確信度が低い行です。内容をご確認ください。"
                        >
                          要確認
                        </span>
                      )}
                    </td>
                    <td>
                      <select
                        value={t.category_id ?? ""}
                        onChange={(e) =>
                          setCategory(t, e.target.value ? Number(e.target.value) : null)
                        }
                      >
                        <option value="">未分類</option>
                        {categories?.map((c) => (
                          <option key={c.id} value={c.id}>
                            {c.name}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className={`num ${amount >= 0 ? "income" : "expense"}`}>
                      {yen(amount)}
                    </td>
                    <td className="num">
                      <button className="secondary" onClick={() => remove(t.id)}>
                        削除
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
