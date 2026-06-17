export type AccountType = "bank" | "credit_card" | "securities";

export const ACCOUNT_TYPE_LABELS: Record<AccountType, string> = {
  bank: "銀行",
  credit_card: "クレジットカード",
  securities: "証券",
};

export interface Account {
  id: number;
  name: string;
  type: AccountType;
  institution: string | null;
  currency: string;
  opening_balance: string;
  created_at: string;
}

export interface Category {
  id: number;
  name: string;
  parent_id: number | null;
  color: string | null;
  is_income: boolean;
  // 振替・投資など家計の収支に算入しないカテゴリ
  is_transfer: boolean;
}

export interface Transaction {
  id: number;
  account_id: number;
  date: string;
  amount: string;
  description: string;
  category_id: number | null;
  raw_text: string | null;
  source_import_id: number | null;
  confidence: number | null;
  reviewed: boolean;
  created_at: string;
}

export type ImportStatus =
  | "pending"
  | "processing"
  | "completed"
  | "failed"
  | "duplicate";

export interface PdfImport {
  id: number;
  account_id: number;
  filename: string;
  sha256: string;
  status: ImportStatus;
  error: string | null;
  transaction_count: number;
  holding_count: number;
  llm_cost_usd: number | null;
  uploaded_at: string;
}

export interface CashflowMonth {
  month: string;
  income: string;
  expense: string;
  net: string;
}

export interface CategoryBreakdown {
  category_id: number | null;
  category_name: string;
  amount: string;
  color: string | null;
}

export interface DashboardCashflow {
  months: CashflowMonth[];
  current_month_by_category: CategoryBreakdown[];
}

export interface NetWorthPoint {
  month: string;
  bank: string;
  securities: string;
  credit_card: string;
  net_worth: string;
}

export interface DashboardNetWorth {
  points: NetWorthPoint[];
}
