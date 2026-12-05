"""Locks the execution rule: prior-bar signal, next open, costs, no look-ahead."""

from __future__ import annotations

import math
import unittest
from datetime import date, timedelta

import pandas as pd

from backtest import config
from backtest.engine import drawdown_series, run_book, run_portfolio


def frame(closes: list[float], opens: list[float] | None = None, start: date = date(2018, 1, 1)) -> pd.DataFrame:
    if opens is None:
        opens = list(closes)
    if len(opens) != len(closes):
        raise ValueError("opens and closes differ in length")
    dates = [start + timedelta(days=i) for i in range(len(closes))]
    return pd.DataFrame(
        {
            "date": dates,
            "open": opens,
            "high": [max(o, c) for o, c in zip(opens, closes)],
            "low": [min(o, c) for o, c in zip(opens, closes)],
            "close": closes,
        }
    )


def sma_at(values: list[float], window: int, index: int) -> float | None:
    if index + 1 < window:
        return None
    chunk = values[index + 1 - window : index + 1]
    return sum(chunk) / window


class EngineTest(unittest.TestCase):
    def test_frozen_parameters(self) -> None:
        self.assertEqual(config.FAST_WINDOW, 50)
        self.assertEqual(config.SLOW_WINDOW, 200)
        self.assertEqual(config.COMMISSION_BPS, 10.0)
        self.assertEqual(config.SLIPPAGE_BPS, 5.0)
        self.assertEqual(config.cost_rate(), 0.0015)
        self.assertEqual(config.SYMBOLS, ("BTCUSDT", "ETHUSDT", "SOLUSDT"))
        self.assertEqual(config.DOWNLOAD_END, "2026-11-30")

    def test_drawdown_is_peak_to_trough(self) -> None:
        self.assertEqual(drawdown_series([100.0, 110.0, 90.0]), [0.0, 0.0, 90.0 / 110.0 - 1.0])

    def test_needs_a_full_warmup(self) -> None:
        df = frame([100.0 + i for i in range(200)])
        with self.assertRaises(RuntimeError):
            run_book(df, fast=50, slow=200, cost_rate=0.0, initial_cash=10_000)

    def test_flat_market_stays_in_cash(self) -> None:
        df = frame([100.0] * 260)
        book = run_book(df, fast=50, slow=200, cost_rate=0.0015, initial_cash=10_000)
        self.assertEqual(book["metrics"]["closed_trades"], 0)
        self.assertEqual(book["metrics"]["open_trades"], 0)
        self.assertAlmostEqual(book["metrics"]["total_return"], 0.0, places=10)
        self.assertTrue(all(point["exposure"] == 0 for point in book["equity"]))
        self.assertLess(book["benchmark"]["total_return"], 0.0)

    def test_uptrend_matches_buy_and_hold(self) -> None:
        closes = [100.0 + i for i in range(280)]
        opens = [closes[0]] + closes[:-1]
        df = frame(closes, opens)
        book = run_book(df, fast=50, slow=200, cost_rate=0.0015, initial_cash=10_000, symbol="UP")
        for point in book["equity"]:
            self.assertAlmostEqual(point["strategy"], point["benchmark"], places=6)
        self.assertEqual(book["metrics"]["closed_trades"], 0)
        self.assertEqual(book["metrics"]["open_trades"], 1)
        self.assertGreater(book["metrics"]["total_return"], 0.0)
        self.assertEqual(book["trades"][0]["entry_price"], opens[200])

    def test_downtrend_stays_in_cash(self) -> None:
        closes = [500.0 - i for i in range(280)]
        opens = [closes[0]] + closes[:-1]
        df = frame(closes, opens)
        book = run_book(df, fast=50, slow=200, cost_rate=0.0015, initial_cash=10_000)
        self.assertTrue(all(point["exposure"] == 0 for point in book["equity"]))
        self.assertAlmostEqual(book["metrics"]["total_return"], 0.0, places=10)
        self.assertLess(book["benchmark"]["total_return"], 0.0)
        self.assertEqual(book["metrics"]["closed_trades"], 0)
        self.assertIsNone(book["metrics"]["win_rate"])

    def test_spike_close_does_not_fill_the_same_bar(self) -> None:
        n = 260
        closes = [100.0] * n
        opens = [100.0] * n
        closes[230] = 10_000.0
        start = date(2018, 1, 1)
        dates = [start + timedelta(days=i) for i in range(n)]
        df = frame(closes, opens, start=start)
        book = run_book(df, fast=50, slow=200, cost_rate=0.0015, initial_cash=10_000, symbol="SPIKE")
        spike = dates[230].isoformat()
        row = next(point for point in book["equity"] if point["date"] == spike)
        self.assertEqual(row["exposure"], 0.0)
        self.assertAlmostEqual(row["strategy"], 10_000.0, places=6)
        self.assertTrue(all(trade["entry_date"] != spike for trade in book["trades"]))
        self.assertEqual(book["trades"][0]["entry_date"], dates[231].isoformat())
        self.assertEqual(book["trades"][0]["entry_price"], 100.0)
        self.assertNotEqual(book["trades"][0]["entry_price"], 10_000.0)

    def test_entries_match_an_independent_prior_bar_signal(self) -> None:
        closes = [100.0 + math.sin(i / 6.0) * 8.0 + i * 0.35 for i in range(360)]
        closes += [closes[-1] - (i + 1) * 0.9 for i in range(160)]
        opens = [price * 0.995 for price in closes]
        fast, slow = 50, 200
        start = date(2018, 1, 1)
        dates = [start + timedelta(days=i) for i in range(len(closes))]
        df = frame(closes, opens, start=start)
        cost = 0.0015
        book = run_book(df, fast=fast, slow=slow, cost_rate=cost, initial_cash=10_000, symbol="PATH")

        position = 0
        expected_entries: list[str] = []
        expected_exits: list[str] = []
        for t in range(1, len(closes)):
            fast_v = sma_at(closes, fast, t - 1)
            slow_v = sma_at(closes, slow, t - 1)
            if fast_v is None or slow_v is None:
                continue
            target = 1 if fast_v > slow_v else 0
            if target == position:
                continue
            if target == 1:
                expected_entries.append(dates[t].isoformat())
            else:
                expected_exits.append(dates[t].isoformat())
            position = target

        self.assertEqual([trade["entry_date"] for trade in book["trades"]], expected_entries)
        closed = [trade for trade in book["trades"] if trade["status"] == "closed"]
        self.assertEqual([trade["exit_date"] for trade in closed], expected_exits)
        self.assertGreaterEqual(len(closed), 1)
        for trade in closed:
            coins = trade["cost_basis"] / (trade["entry_price"] * (1.0 + cost))
            expected = coins * trade["exit_price"] * (1.0 - cost)
            self.assertAlmostEqual(trade["proceeds"], expected, places=6)
            self.assertNotEqual(trade["entry_price"], closes[dates.index(date.fromisoformat(trade["entry_date"]))])
        wins = sum(1 for trade in closed if trade["pnl"] > 0)
        self.assertAlmostEqual(book["metrics"]["win_rate"], wins / len(closed), places=10)
        self.assertEqual(book["metrics"]["closed_trades"], len(closed))
        self.assertEqual(
            book["metrics"]["open_trades"],
            sum(1 for trade in book["trades"] if trade["status"] == "open"),
        )

    def test_costs_lower_a_one_entry_uptrend(self) -> None:
        closes = [100.0 + i for i in range(280)]
        df = frame(closes)
        free = run_book(df, fast=50, slow=200, cost_rate=0.0, initial_cash=10_000)
        paid = run_book(df, fast=50, slow=200, cost_rate=0.0015, initial_cash=10_000)
        self.assertLess(paid["metrics"]["final_equity"], free["metrics"]["final_equity"])

    def test_portfolio_matches_identical_assets_and_waits(self) -> None:
        closes = [100.0 + i * 0.5 for i in range(120)]
        early = frame(closes, start=date(2019, 1, 1))
        late = frame(closes, start=date(2019, 6, 1))
        one = run_book(early, fast=5, slow=20, cost_rate=0.001, initial_cash=10_000, symbol="A")
        port = run_portfolio(
            {"A": early, "B": early},
            ["A", "B"],
            fast=5,
            slow=20,
            cost_rate=0.001,
            initial_cash=10_000,
        )
        self.assertAlmostEqual(port["metrics"]["total_return"], one["metrics"]["total_return"], places=6)
        self.assertEqual(port["metrics"]["open_trades"], 2)

        long_closes = [100.0 + i * 0.4 for i in range(420)]
        early_long = frame(long_closes, start=date(2019, 1, 1))
        late_long = frame(long_closes[:260], start=date(2019, 6, 1))
        book_early = run_book(early_long, fast=5, slow=20, cost_rate=0.001, initial_cash=10_000, symbol="A")
        book_late = run_book(late_long, fast=5, slow=20, cost_rate=0.001, initial_cash=10_000, symbol="B")
        waited = run_portfolio(
            {"A": early_long, "B": late_long},
            ["A", "B"],
            fast=5,
            slow=20,
            cost_rate=0.001,
            initial_cash=10_000,
        )
        self.assertEqual(waited["start"], book_late["start"])
        self.assertLess(book_early["start"], waited["start"])
        self.assertIn("B", waited["sleeve_starts"])


if __name__ == "__main__":
    unittest.main()
