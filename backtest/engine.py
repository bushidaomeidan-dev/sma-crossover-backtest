"""Long-only moving-average crossover, executed on the next bar's open.

Signal on bar t uses only closes through t. The fill, if the position changes,
is the open of bar t+1. Equal moving averages stay in cash. No shorting,
no leverage, and no same-bar fill.
"""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd


def prepare(df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(
        {
            "date": pd.to_datetime(df["date"]).dt.date,
            "open": df["open"].astype(float),
            "high": df["high"].astype(float),
            "low": df["low"].astype(float),
            "close": df["close"].astype(float),
        }
    )
    out = out.sort_values("date").drop_duplicates("date", keep="last")
    upper = out[["open", "close"]].max(axis=1)
    lower = out[["open", "close"]].min(axis=1)
    invalid = (
        (out["open"] <= 0)
        | (out["high"] <= 0)
        | (out["low"] <= 0)
        | (out["close"] <= 0)
        | (out["high"] + 1e-8 < upper)
        | (out["low"] - 1e-8 > lower)
    )
    if bool(invalid.any()):
        raise ValueError(f"{int(invalid.sum())} invalid OHLC rows")
    return out.reset_index(drop=True)


def drawdown_series(values: list[float]) -> list[float]:
    if not values:
        return []
    peak = values[0]
    out: list[float] = []
    for value in values:
        peak = max(peak, value)
        out.append(value / peak - 1.0 if peak > 0 else 0.0)
    return out


def first_trade_date(df: pd.DataFrame, fast: int, slow: int) -> date:
    data = prepare(df)
    fast_sma = data["close"].rolling(fast, min_periods=fast).mean()
    slow_sma = data["close"].rolling(slow, min_periods=slow).mean()
    for t in range(1, len(data)):
        if np.isfinite(fast_sma.iloc[t - 1]) and np.isfinite(slow_sma.iloc[t - 1]):
            return data["date"].iloc[t]
    raise RuntimeError(f"not enough history for a {slow}-day moving average")


def _cagr(initial: float, final: float, start: date, end: date) -> float | None:
    days = (end - start).days
    if days <= 0 or initial <= 0 or final <= 0:
        return None
    return (final / initial) ** (365.25 / days) - 1.0


def _sharpe(values: list[float]) -> float | None:
    arr = np.asarray(values, dtype=float)
    if len(arr) < 3:
        return None
    rets = arr[1:] / arr[:-1] - 1.0
    sd = float(rets.std(ddof=1))
    if sd == 0.0 or not np.isfinite(sd):
        return None
    return float(rets.mean() / sd * np.sqrt(365.0))


def _yearly(points: list[dict], initial: float) -> list[dict]:
    parsed = [
        (date.fromisoformat(point["date"]), point["strategy"], point["benchmark"])
        for point in points
    ]
    last: dict[int, tuple[date, float, float]] = {}
    for day, strat, bench in parsed:
        last[day.year] = (day, strat, bench)
    start_d = parsed[0][0]
    end_d = parsed[-1][0]
    base_s = initial
    base_b = initial
    rows: list[dict] = []
    for year in sorted(last):
        day, strat, bench = last[year]
        partial = False
        if year == start_d.year and (start_d.month != 1 or start_d.day != 1):
            partial = True
        if year == end_d.year and (end_d.month != 12 or end_d.day != 31):
            partial = True
        rows.append(
            {
                "year": year,
                "strategy": strat / base_s - 1.0,
                "benchmark": bench / base_b - 1.0,
                "partial": partial,
            }
        )
        base_s = strat
        base_b = bench
    return rows


def summarize(
    points: list[dict],
    trades: list[dict],
    initial: float,
    liquidated: float,
    bh_liquidated: float,
) -> dict:
    if not points:
        raise RuntimeError("no equity points")
    strat = [float(point["strategy"]) for point in points]
    bench = [float(point["benchmark"]) for point in points]
    strat_dd = drawdown_series(strat)
    bench_dd = drawdown_series(bench)
    equity = []
    for point, sdd, bdd in zip(points, strat_dd, bench_dd):
        equity.append({**point, "strategy_dd": sdd, "benchmark_dd": bdd})
    start = date.fromisoformat(equity[0]["date"])
    end = date.fromisoformat(equity[-1]["date"])
    closed = [trade for trade in trades if trade["status"] == "closed"]
    wins = sum(1 for trade in closed if trade["pnl"] > 0)
    metrics = {
        "total_return": strat[-1] / initial - 1.0,
        "cagr": _cagr(initial, strat[-1], start, end),
        "max_drawdown": min(strat_dd),
        "sharpe": _sharpe(strat),
        "final_equity": strat[-1],
        "liquidated_equity": liquidated,
        "liquidated_return": liquidated / initial - 1.0,
        "win_rate": (wins / len(closed)) if closed else None,
        "win_count": wins,
        "closed_trades": len(closed),
        "open_trades": sum(1 for trade in trades if trade["status"] == "open"),
        "exposure": sum(float(point["exposure"]) for point in points) / len(points),
        "calendar_days": (end - start).days,
        "bars": len(points),
    }
    benchmark = {
        "total_return": bench[-1] / initial - 1.0,
        "cagr": _cagr(initial, bench[-1], start, end),
        "max_drawdown": min(bench_dd),
        "sharpe": _sharpe(bench),
        "final_equity": bench[-1],
        "liquidated_equity": bh_liquidated,
        "liquidated_return": bh_liquidated / initial - 1.0,
        "exposure": 1.0,
    }
    return {
        "start": equity[0]["date"],
        "end": equity[-1]["date"],
        "initial_cash": initial,
        "metrics": metrics,
        "benchmark": benchmark,
        "equity": equity,
        "yearly": _yearly(equity, initial),
        "trades": trades,
    }


def run_book(
    df: pd.DataFrame,
    fast: int,
    slow: int,
    cost_rate: float,
    initial_cash: float,
    trade_start: date | None = None,
    symbol: str = "ASSET",
) -> dict:
    data = prepare(df)
    close = data["close"].to_numpy(dtype=float)
    open_ = data["open"].to_numpy(dtype=float)
    dates = list(data["date"])
    fast_sma = data["close"].rolling(fast, min_periods=fast).mean().to_numpy(dtype=float)
    slow_sma = data["close"].rolling(slow, min_periods=slow).mean().to_numpy(dtype=float)

    cash = float(initial_cash)
    coins = 0.0
    position = 0
    entry: dict | None = None
    trades: list[dict] = []
    points: list[dict] = []

    bh_coins = 0.0
    bh_started = False
    last_close = 0.0

    for t in range(len(data)):
        if t == 0 or not np.isfinite(slow_sma[t - 1]) or not np.isfinite(fast_sma[t - 1]):
            continue
        day: date = dates[t]
        if trade_start is not None and day < trade_start:
            continue

        # Signal uses bar t-1 only. A change fills at this bar's open.
        target = 1 if fast_sma[t - 1] > slow_sma[t - 1] else 0
        px_open = float(open_[t])
        px_close = float(close[t])
        last_close = px_close

        if target != position:
            if target == 1:
                fill = px_open * (1.0 + cost_rate)
                if fill <= 0 or cash <= 0:
                    raise RuntimeError(f"{symbol}: invalid buy on {day.isoformat()}")
                coins = cash / fill
                entry = {
                    "symbol": symbol,
                    "entry_date": day,
                    "entry_price": px_open,
                    "cost_basis": cash,
                }
                cash = 0.0
                position = 1
            else:
                if entry is None or coins <= 0:
                    raise RuntimeError(f"{symbol}: exit without a position on {day.isoformat()}")
                proceeds = coins * px_open * (1.0 - cost_rate)
                cost_basis = float(entry["cost_basis"])
                trades.append(
                    {
                        "symbol": symbol,
                        "entry_date": entry["entry_date"].isoformat(),
                        "entry_price": float(entry["entry_price"]),
                        "exit_date": day.isoformat(),
                        "exit_price": px_open,
                        "status": "closed",
                        "holding_days": (day - entry["entry_date"]).days,
                        "cost_basis": cost_basis,
                        "proceeds": proceeds,
                        "pnl": proceeds - cost_basis,
                        "return": (proceeds - cost_basis) / cost_basis,
                    }
                )
                cash = proceeds
                coins = 0.0
                position = 0
                entry = None

        if not bh_started:
            bh_fill = px_open * (1.0 + cost_rate)
            bh_coins = initial_cash / bh_fill
            bh_started = True

        points.append(
            {
                "date": day.isoformat(),
                "strategy": cash + coins * px_close,
                "benchmark": bh_coins * px_close,
                "exposure": float(position),
            }
        )

    if not points or not bh_started:
        raise RuntimeError(f"{symbol}: not enough history for SMA {fast}/{slow}")

    if position == 1 and entry is not None:
        last_day = date.fromisoformat(points[-1]["date"])
        mtm = coins * last_close
        cost_basis = float(entry["cost_basis"])
        trades.append(
            {
                "symbol": symbol,
                "entry_date": entry["entry_date"].isoformat(),
                "entry_price": float(entry["entry_price"]),
                "exit_date": None,
                "exit_price": None,
                "status": "open",
                "holding_days": (last_day - entry["entry_date"]).days,
                "cost_basis": cost_basis,
                "proceeds": None,
                "pnl": mtm - cost_basis,
                "return": (mtm - cost_basis) / cost_basis,
            }
        )
        liquidated = coins * last_close * (1.0 - cost_rate)
    else:
        liquidated = cash

    bh_liquidated = bh_coins * last_close * (1.0 - cost_rate)
    return summarize(points, trades, initial_cash, liquidated, bh_liquidated)


def run_portfolio(
    frames: dict[str, pd.DataFrame],
    order: tuple[str, ...] | list[str],
    fast: int,
    slow: int,
    cost_rate: float,
    initial_cash: float,
) -> dict:
    starts = {symbol: first_trade_date(frames[symbol], fast, slow) for symbol in order}
    common = max(starts.values())
    sleeve = initial_cash / len(order)
    books = [
        run_book(
            frames[symbol],
            fast,
            slow,
            cost_rate,
            sleeve,
            trade_start=common,
            symbol=symbol,
        )
        for symbol in order
    ]
    maps = [{point["date"]: point for point in book["equity"]} for book in books]
    all_dates = sorted(set().union(*(set(item) for item in maps)))
    last: list[dict | None] = [None] * len(maps)
    points: list[dict] = []
    for day in all_dates:
        current: list[dict] = []
        ready = True
        for index, series in enumerate(maps):
            if day in series:
                last[index] = series[day]
            if last[index] is None:
                ready = False
                break
            current.append(last[index])
        if not ready:
            continue
        points.append(
            {
                "date": day,
                "strategy": sum(float(point["strategy"]) for point in current),
                "benchmark": sum(float(point["benchmark"]) for point in current),
                "exposure": sum(float(point["exposure"]) for point in current) / len(current),
            }
        )
    trades = sorted(
        (trade for book in books for trade in book["trades"]),
        key=lambda trade: (trade["entry_date"], trade["symbol"], trade["status"]),
    )
    liquidated = sum(float(book["metrics"]["liquidated_equity"]) for book in books)
    bh_liquidated = sum(float(book["benchmark"]["liquidated_equity"]) for book in books)
    combined = summarize(points, trades, initial_cash, liquidated, bh_liquidated)
    combined["sleeve_starts"] = {symbol: day.isoformat() for symbol, day in starts.items()}
    return combined
