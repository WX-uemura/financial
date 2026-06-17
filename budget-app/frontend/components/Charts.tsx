"use client";

import {
  Area,
  Bar,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { CashflowMonth, CategoryBreakdown, NetWorthPoint } from "@/lib/types";
import { yen } from "@/lib/api";

const compact = (n: number) =>
  new Intl.NumberFormat("ja-JP", { notation: "compact" }).format(n);

export function CashflowBarChart({ months }: { months: CashflowMonth[] }) {
  const data = months.map((m) => ({
    month: m.month.slice(2), // YY-MM
    収入: Number(m.income),
    支出: Number(m.expense),
    差額: Number(m.net),
  }));
  return (
    <ResponsiveContainer width="100%" height={280}>
      <ComposedChart data={data} margin={{ top: 8, right: 8, left: 8, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#eee" />
        <XAxis dataKey="month" fontSize={12} />
        <YAxis tickFormatter={compact} fontSize={12} width={48} />
        <Tooltip formatter={(v: number) => yen(v)} />
        <Legend />
        <Bar dataKey="収入" fill="#16a34a" radius={[4, 4, 0, 0]} />
        <Bar dataKey="支出" fill="#dc2626" radius={[4, 4, 0, 0]} />
        <Line dataKey="差額" stroke="#2563eb" strokeWidth={2} dot={{ r: 3 }} />
      </ComposedChart>
    </ResponsiveContainer>
  );
}

export function CategoryPieChart({ data }: { data: CategoryBreakdown[] }) {
  const chartData = data
    .filter((d) => Number(d.amount) > 0)
    .map((d) => ({
      name: d.category_name,
      value: Number(d.amount),
      color: d.color || "#9e9e9e",
    }));
  if (chartData.length === 0) {
    return <div className="empty">当月の支出データがありません</div>;
  }
  return (
    <ResponsiveContainer width="100%" height={280}>
      <PieChart>
        <Pie
          data={chartData}
          dataKey="value"
          nameKey="name"
          cx="50%"
          cy="50%"
          outerRadius={100}
          label={(e) => e.name}
        >
          {chartData.map((entry, i) => (
            <Cell key={i} fill={entry.color} />
          ))}
        </Pie>
        <Tooltip formatter={(v: number) => yen(v)} />
      </PieChart>
    </ResponsiveContainer>
  );
}

export function NetWorthChart({ points }: { points: NetWorthPoint[] }) {
  const data = points.map((p) => ({
    month: p.month.slice(2),
    銀行: Number(p.bank),
    証券: Number(p.securities),
    クレカ未払: Number(p.credit_card),
    純資産: Number(p.net_worth),
  }));
  return (
    <ResponsiveContainer width="100%" height={300}>
      <ComposedChart data={data} margin={{ top: 8, right: 8, left: 8, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#eee" />
        <XAxis dataKey="month" fontSize={12} />
        <YAxis tickFormatter={compact} fontSize={12} width={48} />
        <Tooltip formatter={(v: number) => yen(v)} />
        <Legend />
        <Area
          type="monotone"
          dataKey="銀行"
          stackId="assets"
          stroke="#0369a1"
          fill="#7dd3fc"
        />
        <Area
          type="monotone"
          dataKey="証券"
          stackId="assets"
          stroke="#6d28d9"
          fill="#c4b5fd"
        />
        <Line
          type="monotone"
          dataKey="クレカ未払"
          stroke="#f59e0b"
          strokeWidth={1.5}
          strokeDasharray="4 2"
          dot={false}
        />
        <Line type="monotone" dataKey="純資産" stroke="#111827" strokeWidth={2.5} dot={false} />
      </ComposedChart>
    </ResponsiveContainer>
  );
}
