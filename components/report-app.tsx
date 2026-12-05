"use client";

import { useEffect, useMemo, useState } from "react";

import raw from "@/public/backtest.json";

import {
  DualLineChart,
  drawdownDomain,
  equityDomain,
  indexLabel,
  percentAxis,
} from "@/components/charts";
import { SummaryTable, TradeTable, YearlyTable, summaryRows } from "@/components/tables";
import { Button } from "@/components/ui/button";
import { copy, type Lang } from "@/lib/copy";
import { formatMoney, formatNumber, formatPct } from "@/lib/format";
import { asReport, type Book, type Report } from "@/lib/types";

export function ReportApp() {
  const report = asReport(raw);
  if (!report) return <ErrorState />;
  return <ReportView report={report} />;
}

function ReportView({ report }: { report: Report }) {
  const [lang, setLang] = useState<Lang>("en");
  const [view, setView] = useState("portfolio");
  const t = copy[lang];
  const meta = report.meta;
  const headline = report.portfolio;
  const asset = report.assets.find((item) => item.symbol === view);
  const selected: Book = asset ? asset.book : headline;
  const selectedName = asset ? (lang === "zh" ? asset.name_zh : asset.name_en) : t.portfolio;
  const selectedNote = asset
    ? lang === "zh"
      ? asset.sample_zh
      : asset.sample_en
    : lang === "zh"
      ? headline.sample_zh
      : headline.sample_en;
  const rules = lang === "zh" ? meta.rules_zh : meta.rules_en;
  const limits = lang === "zh" ? meta.limitations_zh : meta.limitations_en;

  useEffect(() => {
    document.documentElement.lang = lang === "zh" ? "zh-Hans" : "en";
    document.title = t.title;
  }, [lang, t.title]);

  const series = useMemo(() => {
    const initial = selected.initial_cash;
    return {
      dates: selected.equity.map((point) => point.date),
      strategy: selected.equity.map((point) => (point.strategy / initial) * 100),
      benchmark: selected.equity.map((point) => (point.benchmark / initial) * 100),
      strategyDd: selected.equity.map((point) => point.strategy_dd * 100),
      benchmarkDd: selected.equity.map((point) => point.benchmark_dd * 100),
    };
  }, [selected]);

  const equityScale = equityDomain([...series.strategy, ...series.benchmark]);
  const drawdownScale = drawdownDomain([...series.strategyDd, ...series.benchmarkDd]);
  const metrics = headline.metrics;
  const benchmark = headline.benchmark;
  const showLiquidation =
    Math.abs(metrics.liquidated_equity - metrics.final_equity) / metrics.final_equity > 0.0005;

  return (
    <>
      <a href="#result" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-30 focus:bg-paper focus:px-3 focus:py-2">
        {t.resultKicker}
      </a>
      <header className="sticky top-0 z-20 border-b border-line bg-paper/95 backdrop-blur">
        <div className="h-1 bg-strategy" />
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <p className="text-sm text-muted">{t.kicker}</p>
          <div className="no-print flex items-center gap-1" role="group" aria-label={t.langLabel}>
            <Button variant={lang === "zh" ? "default" : "outline"} aria-pressed={lang === "zh"} onClick={() => setLang("zh")}>
              中文
            </Button>
            <Button variant={lang === "en" ? "default" : "outline"} aria-pressed={lang === "en"} onClick={() => setLang("en")}>
              English
            </Button>
          </div>
        </div>
        <div className="border-t border-[#e2cfad] bg-banner px-4 py-2 text-sm text-banner-ink sm:px-6">
          <p className="mx-auto max-w-5xl">{t.disclaimer}</p>
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-4 py-8 sm:px-6 sm:py-12">
        <p className="text-sm text-strategy">{t.kicker}</p>
        <h1 className="mt-2 max-w-3xl text-3xl sm:text-5xl">{t.title}</h1>
        <p className="mt-4 max-w-3xl text-lg leading-8 text-ink">{t.dek}</p>

        <dl className="mt-8 grid grid-cols-2 gap-px border border-line bg-line md:grid-cols-4">
          <Fact label={t.assets} value="BTC · ETH · SOL" />
          <Fact label={t.timeframe} value={t.dailyUtc} />
          <Fact label={t.rule} value={`SMA ${meta.fast} / ${meta.slow}`} detail={t.longOnly} />
          <Fact label={t.cost} value={t.perSide(meta.cost_bps_per_side)} />
        </dl>
        <p className="mt-2 text-sm text-muted">
          <span className="num">
            {meta.download_start} → {meta.download_end}
          </span>
          {" · "}
          {t.pinned}
        </p>

        <section id="result" className="mt-10 scroll-mt-28">
          <h2 className="text-sm font-sans font-medium text-muted">{t.resultKicker}</h2>
          <p className="mt-3 border-l-4 border-strategy bg-paper-2 px-4 py-3 text-base leading-7">{report.finding[lang]}</p>
          <p className="num mt-4 text-sm text-muted">
            {headline.start} → {headline.end} · {metrics.bars} {t.bars}
          </p>
          <div className="mt-4 grid grid-cols-2 gap-px border border-line bg-line lg:grid-cols-4">
            <Metric
              label={t.totalReturn}
              value={formatPct(metrics.total_return)}
              detail={`${t.buyHold} ${formatPct(benchmark.total_return)}`}
              valueClass={metrics.total_return >= 0 ? "text-up" : "text-down"}
            />
            <Metric
              label={t.maxDrawdown}
              value={formatPct(metrics.max_drawdown)}
              detail={`${t.buyHold} ${formatPct(benchmark.max_drawdown)}`}
              valueClass="text-down"
            />
            <Metric
              label={t.winRate}
              value={metrics.win_rate == null ? "—" : formatPct(metrics.win_rate, 1, false)}
              detail={
                metrics.closed_trades === 0
                  ? t.noClosed
                  : t.closedOf(metrics.win_count, metrics.closed_trades)
              }
            />
            <Metric
              label={t.tradeCount}
              value={String(metrics.closed_trades)}
              detail={t.openCount(metrics.open_trades)}
            />
          </div>
          <p className="mt-3 text-sm leading-6 text-muted">{t.footnote}</p>
          <p className="mt-2 text-sm leading-6">
            {t.caveat}{" "}
            <a className="underline" href="#limits">
              {t.seeLimits}
            </a>
          </p>
          <p className="mt-4 text-xs text-muted">{t.secondary}</p>
          <dl className="mt-2 grid grid-cols-2 gap-x-4 gap-y-3 sm:grid-cols-4">
            <Stat label={t.cagr} value={`${formatPct(metrics.cagr)} / ${formatPct(benchmark.cagr)}`} />
            <Stat label={t.sharpe} value={`${formatNumber(metrics.sharpe)} / ${formatNumber(benchmark.sharpe)}`} />
            <Stat
              label={t.exposure}
              value={`${formatPct(metrics.exposure, 1, false)} / ${formatPct(benchmark.exposure, 0, false)}`}
            />
            <Stat
              label={t.equity}
              value={`${formatMoney(metrics.final_equity)} / ${formatMoney(benchmark.final_equity)}`}
            />
          </dl>
          {showLiquidation ? (
            <p className="mt-3 text-sm text-muted">
              {t.liquidated(formatMoney(metrics.final_equity), formatMoney(metrics.liquidated_equity))}
            </p>
          ) : null}
        </section>

        <section id="compare" className="mt-12 scroll-mt-28">
          <h2 className="text-2xl">{t.tableTitle}</h2>
          <p className="mt-2 max-w-3xl text-sm text-muted">{t.tableHint}</p>
          <div className="mt-4">
            <SummaryTable rows={summaryRows(report, lang, t)} labels={t} selected={asset ? view : "portfolio"} onSelect={setView} />
          </div>
        </section>

        <section id="curves" className="mt-12 scroll-mt-28">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 className="text-2xl">{selectedName}</h2>
              <p className="num text-sm text-muted">
                {selected.start} → {selected.end} · {selected.metrics.bars} {t.bars}
              </p>
            </div>
            <div className="no-print flex flex-wrap gap-1" role="group" aria-label={t.tableTitle}>
              <Button variant={!asset ? "default" : "outline"} aria-pressed={!asset} onClick={() => setView("portfolio")}>
                {t.portfolio}
              </Button>
              {report.assets.map((item) => (
                <Button
                  key={item.symbol}
                  variant={view === item.symbol ? "default" : "outline"}
                  aria-pressed={view === item.symbol}
                  onClick={() => setView(item.symbol)}
                >
                  {lang === "zh" ? item.name_zh : item.name_en}
                </Button>
              ))}
            </div>
          </div>
          {asset ? (
            <p className="mt-3 bg-banner px-3 py-2 text-sm text-banner-ink">
              {t.notHeadline(selectedName, selected.start, selected.end)}
            </p>
          ) : null}
          <p className="mt-3 max-w-3xl text-sm leading-6">{selectedNote}</p>

          <h3 className="mt-8 text-xl">{t.chartTitle}</h3>
          <p className="mt-1 max-w-3xl text-sm text-muted">{t.chartCaption}</p>
          <div className="mt-3">
            <DualLineChart
              dates={series.dates}
              series={[
                { name: t.strategy, values: series.strategy, color: "#143f4a" },
                { name: t.buyHold, values: series.benchmark, color: "#5c5144", dashed: true },
              ]}
              yMin={equityScale.min}
              yMax={equityScale.max}
              formatY={indexLabel}
              ariaLabel={`${t.chartTitle}. ${selected.start} ${selected.end}. ${t.strategy} ${formatPct(selected.metrics.total_return)}. ${t.buyHold} ${formatPct(selected.benchmark.total_return)}.`}
              copy={t}
            />
          </div>

          <h3 className="mt-8 text-xl">{t.drawdownTitle}</h3>
          <p className="mt-1 text-sm text-muted">{t.drawdownCaption}</p>
          <div className="mt-3">
            <DualLineChart
              dates={series.dates}
              series={[
                { name: t.strategy, values: series.strategyDd, color: "#8e342c" },
                { name: t.buyHold, values: series.benchmarkDd, color: "#5c5144", dashed: true },
              ]}
              yMin={drawdownScale.min}
              yMax={drawdownScale.max}
              formatY={percentAxis}
              ariaLabel={`${t.drawdownTitle}. ${t.strategy} ${formatPct(selected.metrics.max_drawdown)}. ${t.buyHold} ${formatPct(selected.benchmark.max_drawdown)}.`}
              copy={t}
            />
          </div>
        </section>

        <section className="mt-12">
          <h2 className="text-2xl">{t.yearlyTitle}</h2>
          <div className="mt-4 max-w-xl">
            <YearlyTable book={selected} labels={t} />
          </div>
        </section>

        <section id="trades" className="mt-12 scroll-mt-28">
          <h2 className="text-2xl">
            {t.tradesTitle}
            <span className="num ml-2 text-base text-muted">{selected.trades.length}</span>
          </h2>
          <p className="mt-2 max-w-3xl text-sm text-muted">{t.tradeNote}</p>
          <div className="mt-4">
            <TradeTable book={selected} labels={t} />
          </div>
        </section>

        <section id="method" className="mt-14 scroll-mt-28 border-t border-line pt-8">
          <h2 className="text-2xl">{t.method}</h2>
          <p className="mt-3 max-w-3xl text-sm leading-6">{t.methodIntro}</p>

          <h3 className="mt-8 text-xl">{t.data}</h3>
          <p className="mt-2 max-w-3xl text-sm leading-7">{lang === "zh" ? meta.source_note_zh : meta.source_note_en}</p>
          <p className="mt-2 text-sm">
            <a className="underline" href={meta.source_url} target="_blank" rel="noreferrer">
              {meta.source_name}
            </a>
            {" · "}
            <a className="underline" href={meta.source_docs} target="_blank" rel="noreferrer">
              {t.docs}
            </a>
          </p>

          <h3 className="mt-8 text-xl">{t.rules}</h3>
          <ol className="mt-2 max-w-3xl list-decimal space-y-2 pl-5 text-sm leading-6">
            {rules.map((rule) => (
              <li key={rule}>{rule}</li>
            ))}
          </ol>

          <h3 className="mt-8 text-xl">{t.costs}</h3>
          <p className="mt-2 max-w-3xl text-sm leading-7">{lang === "zh" ? meta.costs_zh : meta.costs_en}</p>

          <h3 className="mt-8 text-xl">{t.benchmark}</h3>
          <p className="mt-2 max-w-3xl text-sm leading-7">{lang === "zh" ? meta.benchmark_zh : meta.benchmark_en}</p>

          <h3 id="limits" className="mt-8 scroll-mt-28 text-xl">
            {t.limits}
          </h3>
          <ul className="mt-2 max-w-3xl list-disc space-y-2 pl-5 text-sm leading-6">
            {limits.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>

          <details className="mt-6 max-w-3xl text-sm">
            <summary className="cursor-pointer text-muted">{t.fingerprints}</summary>
            <ul className="mt-3 space-y-2">
              {meta.files.map((file) => (
                <li key={file.symbol} className="num break-all text-xs leading-5">
                  {file.symbol} {file.rows} {file.first} → {file.last} {file.sha256}
                </li>
              ))}
            </ul>
          </details>
        </section>
      </main>

      <footer className="border-t border-line px-4 py-8 sm:px-6">
        <div className="mx-auto max-w-5xl text-sm leading-6 text-muted">
          <p>{t.disclaimer}</p>
          <p className="num mt-3">
            {t.generated} {meta.generated_at} · {formatMoney(meta.initial_cash)} {meta.currency}
          </p>
        </div>
      </footer>
    </>
  );
}

function Fact({ label, value, detail }: { label: string; value: string; detail?: string }) {
  return (
    <div className="bg-paper-2 px-3 py-3">
      <dt className="text-xs text-muted">{label}</dt>
      <dd className="mt-1 text-sm font-medium leading-5">
        {value}
        {detail ? <span className="mt-0.5 block font-normal text-muted">{detail}</span> : null}
      </dd>
    </div>
  );
}

function Metric({
  label,
  value,
  detail,
  valueClass = "",
}: {
  label: string;
  value: string;
  detail: string;
  valueClass?: string;
}) {
  return (
    <article className="bg-paper px-3 py-4 sm:px-4">
      <h3 className="text-xs text-muted">{label}</h3>
      <p className={`num mt-2 text-3xl tracking-tight sm:text-4xl ${valueClass}`}>{value}</p>
      <p className="mt-2 text-sm text-muted">{detail}</p>
    </article>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs text-muted">{label}</dt>
      <dd className="num text-sm">{value}</dd>
    </div>
  );
}

function ErrorState() {
  return (
    <main className="mx-auto max-w-xl px-4 py-16">
      <h1 className="text-3xl">{copy.zh.errorTitle}</h1>
      <p className="mt-3 leading-7">{copy.zh.errorBody}</p>
      <h2 className="mt-8 text-2xl">{copy.en.errorTitle}</h2>
      <p className="mt-3 leading-7">{copy.en.errorBody}</p>
      <pre className="num mt-4 overflow-x-auto bg-paper-2 p-3 text-sm">python -m backtest.run</pre>
    </main>
  );
}
