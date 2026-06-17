"use client";

import { useState } from "react";
import { mutate } from "swr";
import { api, useApi } from "@/lib/api";
import {
  Account,
  ACCOUNT_TYPE_LABELS,
  PdfImport,
} from "@/lib/types";

export default function ImportPage() {
  const { data: accounts } = useApi<Account[]>("/api/accounts");
  const { data: imports } = useApi<PdfImport[]>("/api/imports");
  const [accountId, setAccountId] = useState<number | "">("");
  const [file, setFile] = useState<File | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setStatus(null);
    if (!accountId || !file) {
      setError("口座とPDFファイルを選択してください");
      return;
    }
    setBusy(true);
    setStatus("PDFを解析中です。明細件数によって数十秒かかります…");
    const form = new FormData();
    form.append("account_id", String(accountId));
    form.append("file", file);
    try {
      const res = await api.upload<PdfImport>("/api/imports", form);
      setStatus(
        `完了: 取引 ${res.transaction_count} 件、保有 ${res.holding_count} 件を取り込みました` +
          (res.llm_cost_usd ? ` (概算コスト $${res.llm_cost_usd})` : "")
      );
      setFile(null);
      mutate("/api/imports");
    } catch (err) {
      setStatus(null);
      setError(err instanceof Error ? err.message : "インポートに失敗しました");
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: number) {
    if (!confirm("このインポートと取り込んだ取引・保有を削除します。よろしいですか？")) return;
    await api.del(`/api/imports/${id}`);
    mutate("/api/imports");
  }

  const accName = (id: number) => accounts?.find((a) => a.id === id)?.name ?? `#${id}`;

  return (
    <div>
      <h1 className="page-title">PDFインポート</h1>

      <div className="card">
        <h2>明細PDFをアップロード</h2>
        {accounts && accounts.length === 0 ? (
          <div className="empty">
            先に「口座管理」で口座を登録してください。
          </div>
        ) : (
          <form onSubmit={submit}>
            <div className="form-row">
              <select
                value={accountId}
                onChange={(e) => setAccountId(e.target.value ? Number(e.target.value) : "")}
                required
              >
                <option value="">口座を選択</option>
                {accounts?.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.name}（{ACCOUNT_TYPE_LABELS[a.type]}）
                  </option>
                ))}
              </select>
              <input
                type="file"
                accept="application/pdf"
                onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              />
              <button disabled={busy}>{busy ? "解析中…" : "インポート"}</button>
            </div>
          </form>
        )}
        {status && <div className="muted">{status}</div>}
        {error && <div className="error">{error}</div>}
        <p className="muted" style={{ fontSize: 12, marginTop: 12 }}>
          銀行・クレカ・証券の明細PDFに対応。Claudeが内容を読み取り、取引・保有銘柄を自動抽出します。同じPDFの二重取り込みはハッシュで防止されます。
        </p>
      </div>

      <div className="card">
        <h2>インポート履歴</h2>
        {!imports ? (
          <div className="empty">読込中…</div>
        ) : imports.length === 0 ? (
          <div className="empty">まだインポートがありません</div>
        ) : (
          <table>
            <thead>
              <tr>
                <th>ファイル</th>
                <th>口座</th>
                <th>状態</th>
                <th className="num">取引</th>
                <th className="num">保有</th>
                <th className="num">コスト</th>
                <th>日時</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {imports.map((im) => (
                <tr key={im.id}>
                  <td>{im.filename}</td>
                  <td>{accName(im.account_id)}</td>
                  <td>
                    {im.status === "completed"
                      ? "完了"
                      : im.status === "failed"
                        ? "失敗"
                        : im.status}
                    {im.error && (
                      <div className="error" style={{ fontSize: 11 }}>
                        {im.error}
                      </div>
                    )}
                  </td>
                  <td className="num">{im.transaction_count}</td>
                  <td className="num">{im.holding_count}</td>
                  <td className="num">
                    {im.llm_cost_usd != null ? `$${im.llm_cost_usd}` : "—"}
                  </td>
                  <td>{new Date(im.uploaded_at).toLocaleString("ja-JP")}</td>
                  <td className="num">
                    <button className="secondary" onClick={() => remove(im.id)}>
                      取消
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
