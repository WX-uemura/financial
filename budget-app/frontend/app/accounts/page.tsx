"use client";

import { useState } from "react";
import { mutate } from "swr";
import { api, useApi, yen } from "@/lib/api";
import { Account, AccountType, ACCOUNT_TYPE_LABELS } from "@/lib/types";

export default function AccountsPage() {
  const { data: accounts } = useApi<Account[]>("/api/accounts");
  const [name, setName] = useState("");
  const [type, setType] = useState<AccountType>("bank");
  const [institution, setInstitution] = useState("");
  const [opening, setOpening] = useState("0");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function addAccount(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSaving(true);
    try {
      await api.post("/api/accounts", {
        name,
        type,
        institution: institution || null,
        opening_balance: Number(opening) || 0,
      });
      setName("");
      setInstitution("");
      setOpening("0");
      mutate("/api/accounts");
    } catch (err) {
      setError(err instanceof Error ? err.message : "登録に失敗しました");
    } finally {
      setSaving(false);
    }
  }

  async function remove(id: number) {
    if (!confirm("この口座と紐づく取引・明細をすべて削除します。よろしいですか？")) return;
    await api.del(`/api/accounts/${id}`);
    mutate("/api/accounts");
  }

  return (
    <div>
      <h1 className="page-title">口座管理</h1>

      <div className="card">
        <h2>口座を追加</h2>
        <form onSubmit={addAccount}>
          <div className="form-row">
            <input
              placeholder="口座名 (例: 楽天銀行)"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
            />
            <select value={type} onChange={(e) => setType(e.target.value as AccountType)}>
              {(Object.keys(ACCOUNT_TYPE_LABELS) as AccountType[]).map((t) => (
                <option key={t} value={t}>
                  {ACCOUNT_TYPE_LABELS[t]}
                </option>
              ))}
            </select>
            <input
              placeholder="金融機関 (任意)"
              value={institution}
              onChange={(e) => setInstitution(e.target.value)}
            />
            <input
              type="number"
              placeholder="期首残高"
              value={opening}
              onChange={(e) => setOpening(e.target.value)}
              style={{ width: 120 }}
            />
            <button disabled={saving}>追加</button>
          </div>
          {error && <div className="error">{error}</div>}
        </form>
        <p className="muted" style={{ fontSize: 12 }}>
          ※ 期首残高は資産推移の起点です。明細だけでは残高が確定しないため、銀行・証券は現在のおおよその残高を入れておくと推移が正確になります。
        </p>
      </div>

      <div className="card">
        <h2>登録済み口座</h2>
        {!accounts ? (
          <div className="empty">読込中…</div>
        ) : accounts.length === 0 ? (
          <div className="empty">まだ口座がありません</div>
        ) : (
          <table>
            <thead>
              <tr>
                <th>口座名</th>
                <th>種別</th>
                <th>金融機関</th>
                <th className="num">期首残高</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {accounts.map((a) => (
                <tr key={a.id}>
                  <td>{a.name}</td>
                  <td>
                    <span className={`badge pill-${a.type}`}>
                      {ACCOUNT_TYPE_LABELS[a.type]}
                    </span>
                  </td>
                  <td>{a.institution || "—"}</td>
                  <td className="num">{yen(a.opening_balance)}</td>
                  <td className="num">
                    <button className="secondary" onClick={() => remove(a.id)}>
                      削除
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
