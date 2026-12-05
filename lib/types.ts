export type Trade = {
  symbol: string;
  entry_date: string;
  entry_price: number;
  exit_date: string | null;
  exit_price: number | null;
  status: "open" | "closed";
  holding_days: number;
  cost_basis: number;
  proceeds: number | null;
  pnl: number;
  return: number;
};

export type EquityPoint = {
  date: string;
  strategy: number;
  benchmark: number;
  strategy_dd: number;
  benchmark_dd: number;
  exposure: number;
};

export type YearRow = {
  year: number;
  strategy: number;
  benchmark: number;
  partial: boolean;
};

export type Performance = {
  total_return: number;
  cagr: number | null;
  max_drawdown: number;
  sharpe: number | null;
  final_equity: number;
  liquidated_equity: number;
  liquidated_return: number;
  exposure: number;
};

export type StrategyMetrics = Performance & {
  win_rate: number | null;
  win_count: number;
  closed_trades: number;
  open_trades: number;
  calendar_days: number;
  bars: number;
};

export type Book = {
  start: string;
  end: string;
  initial_cash: number;
  metrics: StrategyMetrics;
  benchmark: Performance;
  equity: EquityPoint[];
  yearly: YearRow[];
  trades: Trade[];
};

export type Portfolio = Book & {
  sample_zh: string;
  sample_en: string;
};

export type Asset = {
  symbol: string;
  name_zh: string;
  name_en: string;
  rows: number;
  first: string;
  last: string;
  missing_days: number;
  sha256: string;
  sample_zh: string;
  sample_en: string;
  book: Book;
};

export type DataFile = {
  symbol: string;
  sha256: string;
  rows: number;
  first: string;
  last: string;
  missing_days: number;
};

export type ReportMeta = {
  generated_at: string;
  source_name: string;
  source_url: string;
  source_docs: string;
  source_note_zh: string;
  source_note_en: string;
  timeframe: string;
  timezone: string;
  download_start: string;
  download_end: string;
  fast: number;
  slow: number;
  commission_bps: number;
  slippage_bps: number;
  cost_bps_per_side: number;
  initial_cash: number;
  currency: string;
  rules_zh: string[];
  rules_en: string[];
  costs_zh: string;
  costs_en: string;
  benchmark_zh: string;
  benchmark_en: string;
  limitations_zh: string[];
  limitations_en: string[];
  files: DataFile[];
};

export type Report = {
  meta: ReportMeta;
  finding: { zh: string; en: string };
  portfolio: Portfolio;
  assets: Asset[];
};

export function asReport(value: unknown): Report | null {
  if (!value || typeof value !== "object") return null;
  const report = value as Report;
  if (!report.meta || !report.finding || !report.portfolio || !Array.isArray(report.assets)) {
    return null;
  }
  if (!report.portfolio.metrics || !Array.isArray(report.portfolio.equity)) return null;
  if (!report.finding.zh || !report.finding.en) return null;
  return report;
}
