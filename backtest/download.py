"""Download public Binance spot daily klines.

Uses the public file archive at data.binance.vision only.
No API key, no account, and no order endpoint.

Complete months come from the monthly zip files. The pinned end month
(see config.DOWNLOAD_END) is read from that same archive's daily files,
because the monthly zip for an just-finished month is often not published yet.
"""

from __future__ import annotations

import hashlib
import io
import threading
import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests

from backtest.config import ARCHIVE_ROOT, DOWNLOAD_END, DOWNLOAD_START, SYMBOLS

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
HEADERS = {
    "User-Agent": "public-crypto-backtest/1.0 (educational; no API key; no trading)"
}
_THREAD = threading.local()


@dataclass
class Bar:
    day: date
    open: str
    high: str
    low: str
    close: str
    volume: str


def _session() -> requests.Session:
    session = getattr(_THREAD, "session", None)
    if session is None:
        session = requests.Session()
        session.headers.update(HEADERS)
        _THREAD.session = session
    return session


def _get(url: str) -> bytes | None:
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            response = _session().get(url, timeout=(10, 60))
        except requests.RequestException as exc:
            last_error = exc
            continue
        if response.status_code == 404:
            return None
        if response.status_code >= 500:
            last_error = requests.HTTPError(f"{response.status_code} for {url}")
            continue
        response.raise_for_status()
        return response.content
    raise SystemExit(f"failed to fetch {url}: {last_error}")


def _check_zip(url: str, blob: bytes) -> None:
    checksum = _get(url + ".CHECKSUM")
    if checksum is None:
        raise SystemExit(f"missing checksum for {url}")
    tokens = checksum.decode("utf-8", errors="replace").split()
    digest = next(
        (
            token.lower()
            for token in tokens
            if len(token) == 64 and all(ch in "0123456789abcdefABCDEF" for ch in token)
        ),
        None,
    )
    if digest is None:
        raise SystemExit(f"unreadable checksum for {url}")
    actual = hashlib.sha256(blob).hexdigest()
    if actual != digest:
        raise SystemExit(f"checksum mismatch for {url}")


def _parse_csv(raw: str) -> list[Bar]:
    bars: list[Bar] = []
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split(",")
        if not parts or not parts[0].isdigit():
            continue
        ts = int(parts[0])
        if ts > 10**14:
            ts //= 1000
        day = datetime.fromtimestamp(ts / 1000, tz=timezone.utc).date()
        bars.append(Bar(day, parts[1], parts[2], parts[3], parts[4], parts[5]))
    return bars


def _read_zip(url: str) -> list[Bar] | None:
    blob = _get(url)
    if blob is None:
        return None
    _check_zip(url, blob)
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        names = [name for name in archive.namelist() if name.endswith(".csv")]
        if len(names) != 1:
            raise SystemExit(f"expected one CSV in {url}, found {names}")
        text = archive.read(names[0]).decode("utf-8")
    return _parse_csv(text)


def _months(start: date, end: date):
    year, month = start.year, start.month
    stop = date(end.year, end.month, 1)
    while date(year, month, 1) < stop:
        yield year, month
        month += 1
        if month == 13:
            year, month = year + 1, 1


def _final_days(end: date):
    day = date(end.year, end.month, 1)
    while day <= end:
        yield day
        day += timedelta(days=1)


def _monthly_url(symbol: str, year: int, month: int) -> str:
    stamp = f"{year}-{month:02d}"
    return f"{ARCHIVE_ROOT}/monthly/klines/{symbol}/1d/{symbol}-1d-{stamp}.zip"


def _daily_url(symbol: str, day: date) -> str:
    stamp = day.isoformat()
    return f"{ARCHIVE_ROOT}/daily/klines/{symbol}/1d/{symbol}-1d-{stamp}.zip"


def _fetch_symbol(symbol: str, start: date, end: date) -> list[Bar]:
    months = list(_months(start, end))
    days = list(_final_days(end))
    urls = [_monthly_url(symbol, year, month) for year, month in months]
    urls += [_daily_url(symbol, day) for day in days]
    with ThreadPoolExecutor(max_workers=8) as pool:
        batches = list(pool.map(_read_zip, urls))

    seen = False
    bars: list[Bar] = []
    for url, batch in zip(urls, batches):
        if batch is None:
            if seen:
                raise SystemExit(f"gap in public archive for {symbol}: {url}")
            continue
        seen = True
        bars.extend(batch)
    if not seen:
        raise SystemExit(f"no public klines found for {symbol}")

    kept: dict[date, Bar] = {}
    for bar in bars:
        if start <= bar.day <= end:
            kept[bar.day] = bar
    ordered = [kept[day] for day in sorted(kept)]
    if not ordered:
        raise SystemExit(f"{symbol} has no bars inside {start} .. {end}")
    if ordered[-1].day != end:
        raise SystemExit(f"{symbol} ends on {ordered[-1].day}, expected {end}")
    return ordered


def _missing_days(bars: list[Bar]) -> int:
    if len(bars) < 2:
        return 0
    span = (bars[-1].day - bars[0].day).days + 1
    return span - len(bars)


def _write_csv(symbol: str, bars: list[Bar]) -> Path:
    path = RAW / f"{symbol}.csv"
    lines = ["date,open,high,low,close,volume"]
    for bar in bars:
        lines.append(
            f"{bar.day.isoformat()},{bar.open},{bar.high},{bar.low},{bar.close},{bar.volume}"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def download() -> dict:
    start = date.fromisoformat(DOWNLOAD_START)
    end = date.fromisoformat(DOWNLOAD_END)
    RAW.mkdir(parents=True, exist_ok=True)
    manifest_symbols = {}
    for symbol in SYMBOLS:
        print(f"downloading {symbol} {start.isoformat()} .. {end.isoformat()}", flush=True)
        bars = _fetch_symbol(symbol, start, end)
        path = _write_csv(symbol, bars)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        missing = _missing_days(bars)
        manifest_symbols[symbol] = {
            "rows": len(bars),
            "first": bars[0].day.isoformat(),
            "last": bars[-1].day.isoformat(),
            "missing_days": missing,
            "sha256": digest,
            "path": str(path.relative_to(ROOT)),
        }
        print(
            f"  {len(bars)} rows  {bars[0].day.isoformat()} -> {bars[-1].day.isoformat()}  missing {missing}",
            flush=True,
        )
    manifest = {
        "source": "https://data.binance.vision/",
        "docs": "https://github.com/binance/binance-public-data",
        "note": "Public archive only. No API key and no order endpoint.",
        "interval": "1d",
        "timezone": "UTC",
        "start": DOWNLOAD_START,
        "end": DOWNLOAD_END,
        "downloaded_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "symbols": manifest_symbols,
    }
    return manifest


def main() -> None:
    import json

    manifest = download()
    path = ROOT / "data" / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
