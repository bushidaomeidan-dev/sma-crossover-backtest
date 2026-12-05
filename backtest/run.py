"""Run the frozen backtest and write public/backtest.json.

Reads the committed CSV files. Refuses to run if they do not match
data/manifest.json, so the report cannot silently drift from the pinned data.
"""

from __future__ import annotations

import hashlib
import json
import math
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd

from backtest.config import (
    ASSET_NAMES,
    COMMISSION_BPS,
    DOWNLOAD_END,
    DOWNLOAD_START,
    FAST_WINDOW,
    INITIAL_CASH,
    SLIPPAGE_BPS,
    SLOW_WINDOW,
    SOURCE_DOCS,
    SOURCE_PAGE,
    SYMBOLS,
    TIMEFRAME,
    TIMEZONE,
    cost_rate,
)
from backtest.engine import first_trade_date, prepare, run_book, run_portfolio

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
MANIFEST = ROOT / "data" / "manifest.json"
OUT = ROOT / "public" / "backtest.json"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _missing_days(days: list[date]) -> int:
    if len(days) < 2:
        return 0
    return (days[-1] - days[0]).days + 1 - len(set(days))


def _load(symbol: str, manifest: dict | None) -> pd.DataFrame:
    path = RAW / f"{symbol}.csv"
    if not path.exists():
        raise SystemExit(f"Missing {path}. Run: python -m backtest.download")
    actual = _sha256(path)
    if manifest is not None:
        recorded = manifest["symbols"][symbol]["sha256"]
        if actual != recorded:
            raise SystemExit(
                f"{symbol} CSV hash does not match data/manifest.json. "
                "The report is pinned to the committed files."
            )
    frame = pd.read_csv(path)
    return frame


def _scrub(value):
    if value is None or isinstance(value, (str, int, bool)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise SystemExit("non-finite number in report")
        return round(value, 6)
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(key): _scrub(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_scrub(item) for item in value]
    if hasattr(value, "item"):
        return _scrub(value.item())
    raise SystemExit(f"cannot serialize {type(value)!r}")


def _pct(value: float) -> str:
    return f"{value * 100:+.2f}%".replace("-", "−")


def _finding(book: dict, assets: list[dict]) -> dict[str, str]:
    start = book["start"]
    end = book["end"]
    strat = book["metrics"]["total_return"]
    bench = book["benchmark"]["total_return"]
    strat_dd = book["metrics"]["max_drawdown"]
    bench_dd = book["benchmark"]["max_drawdown"]
    if strat < bench:
        ret_zh, ret_en = "低于", "below"
    elif strat > bench:
        ret_zh, ret_en = "高于", "above"
    else:
        ret_zh, ret_en = "等于", "level with"
    if strat_dd > bench_dd:
        dd_zh, dd_en = "更浅", "shallower"
    elif strat_dd < bench_dd:
        dd_zh, dd_en = "更深", "deeper"
    else:
        dd_zh, dd_en = "相同", "the same"
    behind = [
        asset
        for asset in assets
        if asset["book"]["metrics"]["total_return"] < asset["book"]["benchmark"]["total_return"]
    ]
    if behind:
        names_zh = "、".join(asset["name_zh"] for asset in behind)
        names_en = ", ".join(asset["name_en"] for asset in behind)
        split_zh = f"分资产并不都如此：{names_zh}在自己的样本里，策略总收益低于买入持有。"
        split_en = f"That is not true of every asset: on its own sample, {names_en} finished below buy-and-hold."
    else:
        split_zh = "这一对照只描述等权组合，各资产的数字在下表。"
        split_en = "That comparison is only the equal-weight book. Each asset is in the table below."
    zh = (
        f"共同样本是 {start} 至 {end}（UTC）。50 日与 200 日窗口在算出这些数字之前就写死了。"
        f"等权组合总收益 {_pct(strat)}，买入持有 {_pct(bench)}，组合{ret_zh}买入持有。"
        f"最大回撤组合 {_pct(strat_dd)}，买入持有 {_pct(bench_dd)}，组合回撤{dd_zh}。"
        f"{split_zh}费用已计入。这不是优选参数，也不是对未来收益的估计。"
    )
    en = (
        f"The common sample is {start} through {end} (UTC). "
        f"The 50- and 200-day windows were fixed before these numbers were computed. "
        f"The equal-weight book returned {_pct(strat)}; buy-and-hold returned {_pct(bench)}. "
        f"The book finished {ret_en} buy-and-hold. "
        f"Maximum drawdown was {_pct(strat_dd)} for the book and {_pct(bench_dd)} for buy-and-hold, "
        f"so the book's drawdown was {dd_en}. "
        f"{split_en} "
        "Costs are included. This is not an optimized parameter set and it is not an estimate of future returns."
    )
    return {"zh": zh, "en": en}


def _rules() -> tuple[list[str], list[str]]:
    zh = [
        "用已经收盘的价格计算 50 日与 200 日简单移动平均。快线严格高于慢线才持有；相等或更低都空仓。",
        "t 日收盘之后才知道当天的信号。仓位变化在下一根日线的开盘价成交，不在信号当天成交。",
        "每个资产只有两种仓位：100% 或多头现金 100%。不做空，不加杠杆。现金收益按 0。",
        "三个资产各自发信号，组合不在币之间择强轮动。",
        "等权组合在共同起始日把 10,000 USDT 分成三份，之后不再平衡，盈亏会让权重漂移。",
    ]
    en = [
        "The 50-day and 200-day simple moving averages use closes that have already printed. The strategy is long only when the fast average is strictly above the slow average. A tie is cash.",
        "The signal for day t is known only after that close. Any position change fills at the next daily bar's open, not on the signal bar.",
        "Each asset is either 100% long or 100% cash. No shorting and no leverage. Cash earns zero.",
        "Each asset signals on its own. The book does not rotate into whichever coin looks strongest.",
        "On the common start date the 10,000 USDT stake is split into three equal sleeves and is not rebalanced afterward, so weights drift with gains and losses.",
    ]
    return zh, en


def _limitations(files: list[dict]) -> tuple[list[str], list[str]]:
    gap_bits = [f"{item['symbol']} {item['missing_days']}" for item in files if item["missing_days"]]
    if gap_bits:
        gap_zh = "本次下载里，缺失的 UTC 日期数量为：" + "，".join(f"{bit} 天" for bit in gap_bits) + "。缺失日不补造价格。"
        gap_en = "Missing UTC dates in this download: " + ", ".join(f"{bit} days" for bit in gap_bits) + ". Missing days are not filled with invented prices."
    else:
        gap_zh = "三个交易对在各自第一天和最后一天之间没有缺失的 UTC 日期。即便如此，也没有把日线补成更高频的路径。"
        gap_en = "None of the three pairs is missing a UTC date between its first and last bar. That still does not turn a daily bar into a tradable intraday path."
    zh = [
        "50 与 200 是事先写定的常用窗口，不是搜出来的。换一组窗口，数字就会变。",
        "这里只报告这一次样本内结果，没有再留一段从未参与规则设计的检验期。规则虽未按盈亏调参，仍可能碰巧贴合这段行情。",
        "只纳入了至今仍是主流的 BTC、ETH 和 SOL，有幸存者偏差。已经消失的标的不在样本里。",
        "假设下一根日线的开盘价可以按全额资金成交，市场冲击只由固定的 5 bps 代表。没有模拟订单簿深度、跳空超出滑点，或成交失败。",
        "胜率的分母是很少的已平仓来回交易，而且不按金额加权。未平仓的浮动盈亏会影响总收益，但不进入胜率。",
        "没有计入 USDT 脱锚、稳定币利息、充提和停牌。这是现货，没有合约资金费。日线以 UTC 0 点为界。",
        gap_zh,
        "主结果按最后一根收盘价盯市，不强制平仓。期末若仍持仓，强平对照数只作附注。",
    ]
    en = [
        "The 50- and 200-day windows were written down in advance. They were not searched. A different pair of windows would produce different numbers.",
        "This is one in-sample report. There is no later period that was sealed off from the rule. The rule was not fit to the profit, and it can still fit this history by chance.",
        "The universe is BTC, ETH, and SOL, coins that are still widely traded. That is survivorship bias. Coins that disappeared are absent.",
        "The next daily open is assumed to fill the whole stake. Market impact is a flat 5 bps. Depth, gaps larger than that, and failed fills are not modeled.",
        "Win rate divides by a small number of closed round trips and does not weight by size. Unrealized P&L changes total return and is excluded from the win rate.",
        "USDT depegs, stablecoin yield, transfers, and halted markets are not modeled. This is spot, so there is no perpetual funding rate. Daily bars use the UTC midnight boundary.",
        gap_en,
        "The headline result is marked to the last close and is not forced flat. If a position is still open, the liquidated figure is only a footnote.",
    ]
    return zh, en


def build_report() -> dict:
    manifest = None
    if MANIFEST.exists():
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    frames = {}
    files = []
    for symbol in SYMBOLS:
        raw = _load(symbol, manifest)
        data = prepare(raw)
        frames[symbol] = raw
        days = list(data["date"])
        files.append(
            {
                "symbol": symbol,
                "sha256": _sha256(RAW / f"{symbol}.csv"),
                "rows": len(data),
                "first": days[0].isoformat(),
                "last": days[-1].isoformat(),
                "missing_days": _missing_days(days),
            }
        )
        print(
            f"{symbol} close {data['close'].iloc[0]:.4f} -> {data['close'].iloc[-1]:.4f}  rows {len(data)}",
            flush=True,
        )

    rate = cost_rate()
    portfolio = run_portfolio(frames, SYMBOLS, FAST_WINDOW, SLOW_WINDOW, rate, INITIAL_CASH)
    starts = {symbol: first_trade_date(frames[symbol], FAST_WINDOW, SLOW_WINDOW) for symbol in SYMBOLS}
    latest = max(starts, key=lambda symbol: starts[symbol])
    latest_zh, latest_en = ASSET_NAMES[latest]

    portfolio_book = {key: value for key, value in portfolio.items() if key != "sleeve_starts"}
    portfolio_book["sample_zh"] = (
        f"等权组合从 {portfolio_book['start']} 到 {portfolio_book['end']}。"
        f"共同起点由{latest_zh}（{latest}）决定，因为它的 {SLOW_WINDOW} 日均线最晚可用。"
        f"更早的单资产行情留在各自行里，不并入这一行。"
        f"起始 {INITIAL_CASH:,.0f} USDT 分成 {len(SYMBOLS)} 份，之后不再平衡。"
    )
    portfolio_book["sample_en"] = (
        f"The equal-weight book runs from {portfolio_book['start']} through {portfolio_book['end']}. "
        f"The shared start is set by {latest_en} ({latest}), whose {SLOW_WINDOW}-day average is ready last. "
        f"Earlier single-asset history stays on those rows and is not folded into this one. "
        f"The {INITIAL_CASH:,.0f} USDT stake is split into {len(SYMBOLS)} sleeves and is not rebalanced."
    )

    assets = []
    for symbol in SYMBOLS:
        name_zh, name_en = ASSET_NAMES[symbol]
        book = run_book(
            frames[symbol],
            FAST_WINDOW,
            SLOW_WINDOW,
            rate,
            INITIAL_CASH,
            symbol=symbol,
        )
        info = next(item for item in files if item["symbol"] == symbol)
        if symbol == latest and book["start"] != portfolio_book["start"]:
            raise SystemExit(f"{symbol} start {book['start']} != portfolio {portfolio_book['start']}")
        if symbol != latest and book["start"] > portfolio_book["start"]:
            raise SystemExit(f"{symbol} starts after the equal-weight book")
        assets.append(
            {
                "symbol": symbol,
                "name_zh": name_zh,
                "name_en": name_en,
                "rows": info["rows"],
                "first": info["first"],
                "last": info["last"],
                "missing_days": info["missing_days"],
                "sha256": info["sha256"],
                "sample_zh": (
                    f"{name_zh}单独从 {book['start']} 到 {book['end']}，起点资金同样是 {INITIAL_CASH:,.0f} USDT。"
                    "它和等权组合不是同一笔钱，区间也不一定相同。"
                ),
                "sample_en": (
                    f"{name_en} on its own runs from {book['start']} through {book['end']}, "
                    f"also starting from {INITIAL_CASH:,.0f} USDT. "
                    "This is not the same stake as the equal-weight book, and the window may differ."
                ),
                "book": book,
            }
        )

    rules_zh, rules_en = _rules()
    limits_zh, limits_en = _limitations(files)
    continuous = all(item["missing_days"] == 0 for item in files)
    gap_sentence_zh = (
        "三个文件在各自首尾之间的 UTC 日线是连续的。"
        if continuous
        else "有缺失日期，见文末局限，缺失日没有补价格。"
    )
    gap_sentence_en = (
        "Each file is continuous between its first and last UTC date."
        if continuous
        else "Some UTC dates are missing; see the limitations. Missing days are not filled."
    )
    source_zh = (
        "行情来自 Binance 的公开历史归档 data.binance.vision，现货日线，没有使用 API 密钥，也没有访问任何下单接口。"
        "api.binance.com 在部分网络会返回 451，因此这里不走那个接口。"
        f"完整月份使用月度压缩包；{DOWNLOAD_END[:7]} 的月度包在构建时尚未发布，该月改用同一归档的日度文件。"
        f"报告截止日固定为 {DOWNLOAD_END}，即构建日 2026-12-05 之前的最后一个完整自然月。报价为 USDT。"
        f"{gap_sentence_zh}"
    )
    source_en = (
        "Prices are Binance spot daily bars from the public archive at data.binance.vision. "
        "The download uses no API key and no order endpoint. "
        "The api.binance.com REST host returns HTTP 451 from some networks, so the pipeline does not call it. "
        f"Complete months come from the monthly archives. The {DOWNLOAD_END[:7]} monthly file was not published at build time, so that month uses the same archive's daily files. "
        f"The sample ends on {DOWNLOAD_END}, the last complete calendar month before the build date of 2026-12-05. Quotes are in USDT. "
        f"{gap_sentence_en}"
    )
    costs_zh = (
        f"每一边按成交额收取 {COMMISSION_BPS:.0f} bps 手续费，并再加 {SLIPPAGE_BPS:.0f} bps 不利滑点，合计 {COMMISSION_BPS + SLIPPAGE_BPS:.0f} bps。"
        "开仓和平仓都扣。这是研究假设，不是某个 VIP 等级或 BNB 抵扣后的费率，也没有按订单簿重新估计。"
    )
    costs_en = (
        f"Each fill pays {COMMISSION_BPS:.0f} bps of commission plus {SLIPPAGE_BPS:.0f} bps of adverse slippage, "
        f"{COMMISSION_BPS + SLIPPAGE_BPS:.0f} bps per side. Entries and exits both pay. "
        "This is a research assumption, not a VIP tier or a BNB-discounted schedule, and it is not estimated from an order book."
    )
    benchmark_zh = (
        "买入持有在同一根起始日线的开盘价买入，付同样的开仓成本，之后一直持有到样本结束。"
        "主结果按最后一根收盘价盯市，不强制平仓。若期末仍持仓，页面另给一个按该收盘价扣掉平仓费用的对照净值，那个数字不替换主结果。"
    )
    benchmark_en = (
        "Buy-and-hold buys the same starting bar's open, pays the same entry cost, and holds through the end of that sample. "
        "The headline result is marked to the last close and is not forced flat. "
        "If a position is still open, the page also shows a liquidation value at that close after the exit cost. That figure does not replace the headline."
    )
    report = {
        "meta": {
            "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "source_name": "Binance public data archive",
            "source_url": SOURCE_PAGE,
            "source_docs": SOURCE_DOCS,
            "source_note_zh": source_zh,
            "source_note_en": source_en,
            "timeframe": TIMEFRAME,
            "timezone": TIMEZONE,
            "download_start": DOWNLOAD_START,
            "download_end": DOWNLOAD_END,
            "fast": FAST_WINDOW,
            "slow": SLOW_WINDOW,
            "commission_bps": COMMISSION_BPS,
            "slippage_bps": SLIPPAGE_BPS,
            "cost_bps_per_side": COMMISSION_BPS + SLIPPAGE_BPS,
            "initial_cash": INITIAL_CASH,
            "currency": "USDT",
            "rules_zh": rules_zh,
            "rules_en": rules_en,
            "costs_zh": costs_zh,
            "costs_en": costs_en,
            "benchmark_zh": benchmark_zh,
            "benchmark_en": benchmark_en,
            "limitations_zh": limits_zh,
            "limitations_en": limits_en,
            "files": files,
        },
        "finding": _finding(portfolio_book, assets),
        "portfolio": portfolio_book,
        "assets": assets,
    }
    _assert_sane(report)
    return _scrub(report)


def _assert_sane(report: dict) -> None:
    books = [report["portfolio"], *[asset["book"] for asset in report["assets"]]]
    for book in books:
        metrics = book["metrics"]
        if metrics["max_drawdown"] > 0:
            raise SystemExit("max drawdown must be <= 0")
        if metrics["final_equity"] <= 0:
            raise SystemExit("final equity must be positive")
        if metrics["win_rate"] is not None and not 0 <= metrics["win_rate"] <= 1:
            raise SystemExit("win rate out of range")
        dates = [point["date"] for point in book["equity"]]
        if dates != sorted(dates) or dates[0] != book["start"] or dates[-1] != book["end"]:
            raise SystemExit("equity dates are inconsistent")
        if book["start"] < DOWNLOAD_START or book["end"] > DOWNLOAD_END:
            raise SystemExit("book window escapes the pinned download range")


def _print_summary(report: dict) -> None:
    book = report["portfolio"]
    metrics = book["metrics"]
    bench = book["benchmark"]
    print(f"PORTFOLIO {book['start']} -> {book['end']}")
    print(
        "  strategy "
        f"return {metrics['total_return']:.4%}  cagr {metrics['cagr']:.4%}  "
        f"dd {metrics['max_drawdown']:.4%}  win {metrics['win_count']}/{metrics['closed_trades']} "
        f"open {metrics['open_trades']}  exposure {metrics['exposure']:.2%}  "
        f"equity {metrics['final_equity']:.2f}  liq {metrics['liquidated_equity']:.2f}"
    )
    print(
        "  buyhold  "
        f"return {bench['total_return']:.4%}  cagr {bench['cagr']:.4%}  "
        f"dd {bench['max_drawdown']:.4%}  equity {bench['final_equity']:.2f}"
    )
    for asset in report["assets"]:
        item = asset["book"]
        m = item["metrics"]
        b = item["benchmark"]
        print(
            f"{asset['symbol']} {item['start']} -> {item['end']}  "
            f"strat {m['total_return']:.4%} dd {m['max_drawdown']:.4%} "
            f"win {m['win_count']}/{m['closed_trades']} open {m['open_trades']}  "
            f"hold {b['total_return']:.4%} dd {b['max_drawdown']:.4%}"
        )


def main() -> None:
    report = build_report()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _print_summary(report)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
