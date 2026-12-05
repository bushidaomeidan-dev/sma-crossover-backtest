import { formatMoney, formatPct, formatPrice, returnClass } from "@/lib/format";
import type { Copy, Lang } from "@/lib/copy";
import type { Book, Performance, Report, StrategyMetrics } from "@/lib/types";

type Row = {
  id: string;
  name: string;
  symbol: string;
  start: string;
  end: string;
  metrics: StrategyMetrics;
  benchmark: Performance;
};

export function summaryRows(report: Report, lang: Lang, labels: Copy): Row[] {
  return [
    {
      id: "portfolio",
      name: labels.portfolio,
      symbol: "BTC · ETH · SOL",
      start: report.portfolio.start,
      end: report.portfolio.end,
      metrics: report.portfolio.metrics,
      benchmark: report.portfolio.benchmark,
    },
    ...report.assets.map((asset) => ({
      id: asset.symbol,
      name: lang === "zh" ? asset.name_zh : asset.name_en,
      symbol: asset.symbol,
      start: asset.book.start,
      end: asset.book.end,
      metrics: asset.book.metrics,
      benchmark: asset.book.benchmark,
    })),
  ];
}

export function SummaryTable({
  rows,
  labels,
  selected,
  onSelect,
}: {
  rows: Row[];
  labels: Copy;
  selected: string;
  onSelect: (id: string) => void;
}) {
  return (
    <div className="overflow-x-auto">
      <table className="report-table">
        <thead>
          <tr>
            <th>{labels.colSample}</th>
            <th>{labels.colWindow}</th>
            <th className="num">{labels.colStrat}</th>
            <th className="num">{labels.colHold}</th>
            <th className="num">{labels.colStratDd}</th>
            <th className="num">{labels.colHoldDd}</th>
            <th className="num">{labels.colWin}</th>
            <th className="num">{labels.colTrades}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const win =
              row.metrics.closed_trades === 0
                ? "—"
                : `${row.metrics.win_count}/${row.metrics.closed_trades}`;
            return (
              <tr
                key={row.id}
                className={selected === row.id ? "is-selected" : undefined}
                aria-selected={selected === row.id}
                tabIndex={0}
                onClick={() => onSelect(row.id)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" || event.key === " ") {
                    event.preventDefault();
                    onSelect(row.id);
                  }
                }}
              >
                <td>
                  <div className="font-medium">{row.name}</div>
                  <div className="text-xs text-muted">{row.symbol}</div>
                </td>
                <td className="num whitespace-nowrap">
                  {row.start}
                  <span className="text-muted"> → </span>
                  {row.end}
                </td>
                <td className={`num ${row.metrics.total_return >= 0 ? "text-up" : "text-down"}`}>
                  {formatPct(row.metrics.total_return)}
                </td>
                <td className="num">{formatPct(row.benchmark.total_return)}</td>
                <td className="num text-down">{formatPct(row.metrics.max_drawdown)}</td>
                <td className="num">{formatPct(row.benchmark.max_drawdown)}</td>
                <td className="num">{win}</td>
                <td className="num">
                  {row.metrics.closed_trades}
                  {row.metrics.open_trades > 0 ? (
                    <div className="text-xs font-sans text-muted">{labels.openCount(row.metrics.open_trades)}</div>
                  ) : null}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function YearlyTable({ book, labels }: { book: Book; labels: Copy }) {
  const partial = book.yearly.some((row) => row.partial);
  return (
    <div>
      <div className="overflow-x-auto">
        <table className="report-table plain-table">
          <thead>
            <tr>
              <th>{labels.year}</th>
              <th className="num">{labels.strategy}</th>
              <th className="num">{labels.buyHold}</th>
            </tr>
          </thead>
          <tbody>
            {book.yearly.map((row) => (
              <tr key={row.year}>
                <td className="num">
                  {row.year}
                  {row.partial ? "*" : ""}
                </td>
                <td className={`num ${returnClass(row.strategy)}`}>{formatPct(row.strategy)}</td>
                <td className="num">{formatPct(row.benchmark)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {partial ? <p className="mt-2 text-xs text-muted">{labels.partialNote}</p> : null}
    </div>
  );
}

export function TradeTable({ book, labels }: { book: Book; labels: Copy }) {
  if (book.trades.length === 0) {
    return <p className="text-sm text-muted">{labels.emptyTrades}</p>;
  }
  return (
    <div className="overflow-x-auto">
      <table className="report-table plain-table">
        <thead>
          <tr>
            <th>{labels.colAsset}</th>
            <th>{labels.colEntry}</th>
            <th className="num">{labels.colEntryPx}</th>
            <th>{labels.colExit}</th>
            <th className="num">{labels.colExitPx}</th>
            <th className="num">{labels.colDays}</th>
            <th className="num">{labels.colReturn}</th>
            <th className="num">{labels.colPnl}</th>
            <th>{labels.colStatus}</th>
          </tr>
        </thead>
        <tbody>
          {book.trades.map((trade) => (
            <tr key={`${trade.symbol}-${trade.entry_date}-${trade.status}`}>
              <td className="num">{trade.symbol.replace("USDT", "")}</td>
              <td className="num whitespace-nowrap">{trade.entry_date}</td>
              <td className="num">{formatPrice(trade.entry_price)}</td>
              <td className="num whitespace-nowrap">{trade.exit_date ?? "—"}</td>
              <td className="num">{trade.exit_price == null ? "—" : formatPrice(trade.exit_price)}</td>
              <td className="num">{trade.holding_days}</td>
              <td className={`num ${returnClass(trade.return)}`}>{formatPct(trade.return)}</td>
              <td className={`num ${returnClass(trade.pnl)}`}>{formatMoney(trade.pnl, 0, true)}</td>
              <td>{trade.status === "open" ? labels.open : labels.closed}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
