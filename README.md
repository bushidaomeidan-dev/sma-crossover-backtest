# 双均线交叉：可复现的加密货币公开回测

一份静态报告，外加从真实行情生成这份报告的代码。策略在看到绩效之前就写死了：日线 50/200 简单移动平均，只做多，信号在收盘确认，下一根开盘成交，并与买入持有对照。数字没有为了好看而调参。结果里有跑赢，也有明显没跑赢。

这是历史模拟，不是投资建议，也不是实盘。

在线阅读这份静态报告，不用在本地构建：[https://bushidaomeidan-dev.github.io/sma-crossover-backtest/](https://bushidaomeidan-dev.github.io/sma-crossover-backtest/)

## 策略与区间

- 数据：Binance 公开历史归档 [data.binance.vision](https://data.binance.vision/) 的现货日线（`BTCUSDT`、`ETHUSDT`、`SOLUSDT`）。不使用 API 密钥，不连接任何下单接口。`api.binance.com` 在部分网络会返回 451，所以下载走官方归档。
- 行情：2017-08-17 至 2026-11-30（UTC）。截止日是构建日 2026-12-05 之前的最后一个完整自然月，事先固定。2026-11 的月度包当时还没发布，该月用同一归档的日度文件。
- 规则：快线严格高于慢线则下一根日线开盘满仓，否则空仓持有 USDT。不做空，不加杠杆，现金收益为 0。
- 成本：每边 10 bps 手续费 + 5 bps 滑点，开仓和平仓都扣。这是假设，不是 VIP 费率。
- 等权组合：从三个资产都能交易的第一天起，把 10,000 USDT 分成三份，之后不再平衡。共同起点由索拉纳决定，因为它的 200 日均线最晚就绪。
- 基准：同一起点开盘买入并持有，只付一次开仓成本。主结果按收盘市值，不强制期末平仓。

## 主要结果

等权组合，2021-02-27 至 2026-11-30：

| | 策略 | 买入持有 |
| --- | --- | --- |
| 总收益 | +212.35% | +159.03% |
| 年化 | +21.89% | +17.98% |
| 最大回撤 | −74.82% | −91.91% |
| 胜率 | 50%（9/18 笔已平仓） | — |
| 未平仓 | 3（不计入胜率） | 一直持有 |
| 夏普（rf=0，√365） | 0.63 | 0.62 |
| 在市时间 | 53.8% | 100% |
| 期末净值 | 31,235 USDT | 25,903 USDT |

回撤仍然很深。夏普和买入持有几乎一样。胜率只有 18 笔，不稳定。

分资产不能和上面这行相加，区间也不完全相同：

- 比特币，2018-03-05 至 2026-11-30：策略 +226.55%，买入持有 +416.92%。策略没有跑赢持有。回撤 −66.81% / −76.63%。已平仓 5 胜 / 9 笔，另有 1 笔未平仓。
- 以太坊，同一窗口：策略 +130.99%，买入持有 +91.90%。回撤 −78.96% / −90.14%。5/9，另有 1 笔未平仓。
- 索拉纳，2021-02-27 至 2026-11-30：策略 +633.55%，买入持有 +433.34%。回撤 −78.48% / −96.27%。2/6，另有 1 笔未平仓。

## 如何运行

已提交的 CSV 可以不联网复现报告。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest backtest.test_engine
python -m backtest.run
npm install
npm run dev
```

浏览器打开 [http://127.0.0.1:47231](http://127.0.0.1:47231)。页面读的是 `public/backtest.json`。

重新下载公开行情再生成（需要网络，不需要密钥）：

```bash
source .venv/bin/activate
python -m backtest.download
python -m backtest.run
```

或者 `./scripts/reproduce.sh`，加 `--download` 会先重新下载。若 Binance 以后修订了历史文件，CSV 的 sha256 会和 `data/manifest.json` 不一致，`backtest.run` 会拒绝混用。

静态导出：

```bash
npm run build
```

产物在 `out/`。用任意静态文件服务器打开。不要用 `file://` 直接打开，脚本路径对不上。

这条本地构建不带路径前缀，`out/` 仍从站点根目录打开。GitHub Pages 用同一次 `npm run build`，但设置 `GITHUB_PAGES=true`：这时 `basePath` 和 `assetPrefix` 是 `/sma-crossover-backtest`，并打开 `trailingSlash`。在线地址是 [https://bushidaomeidan-dev.github.io/sma-crossover-backtest/](https://bushidaomeidan-dev.github.io/sma-crossover-backtest/)。

## 免责声明

本仓库全部结果来自历史数据回测与模拟，只用于学习和展示方法。不构成投资建议，不构成买卖要约。过去的表现不能预测未来收益。这里没有交易所账户，没有交易密钥，不会发送订单，也不进行实盘交易。

## 目录

- `backtest/config.py`：事先写定的参数
- `backtest/download.py`：只从公开归档下载日线
- `backtest/engine.py`：下一根开盘成交的回测
- `backtest/run.py`：写出 `public/backtest.json`
- `backtest/test_engine.py`：锁住“不用信号当天的收盘价成交”
- `data/raw/`：已提交的日线
- `data/manifest.json`：文件校验和

---

# SMA crossover: a reproducible public crypto backtest

A static report, plus the code that builds it from real prices. The strategy was frozen before any performance number was computed: a daily 50/200 simple moving-average crossover, long only, with the signal known at the close and the fill on the next bar's open, compared with buy-and-hold. Nothing was tuned to make the curve look better. Some comparisons win. One important one does not.

This is a historical simulation. It is not investment advice and it is not live trading.

Read the static report without a local build: [https://bushidaomeidan-dev.github.io/sma-crossover-backtest/](https://bushidaomeidan-dev.github.io/sma-crossover-backtest/)

## Strategy and period

- Data: Binance spot daily bars from the public archive [data.binance.vision](https://data.binance.vision/) for `BTCUSDT`, `ETHUSDT`, and `SOLUSDT`. No API key and no order endpoint. `api.binance.com` returns HTTP 451 from some networks, so the download uses the official archive instead.
- Prices: 2017-08-17 through 2026-11-30 (UTC). The end date is the last complete calendar month before the build date of 2026-12-05, chosen in advance. The November 2026 monthly zip was not published yet, so that month uses the archive's daily files.
- Rule: if the fast average is strictly above the slow average, go fully long on the next daily open; otherwise hold USDT. No shorting, no leverage, and cash earns zero.
- Cost: 10 bps commission plus 5 bps slippage per side, charged on entries and exits. This is an assumption, not a VIP fee schedule.
- Equal-weight book: on the first day all three assets are tradable, 10,000 USDT is split into three sleeves and never rebalanced. The shared start is set by Solana, whose 200-day average is ready last.
- Benchmark: buy the same open and hold, paying the entry cost once. The headline result is marked to the close and is not forced flat at the end.

## Headline results

Equal-weight book, 2021-02-27 through 2026-11-30:

| | Strategy | Buy and hold |
| --- | --- | --- |
| Total return | +212.35% | +159.03% |
| CAGR | +21.89% | +17.98% |
| Maximum drawdown | −74.82% | −91.91% |
| Win rate | 50% (9 of 18 closed trades) | — |
| Still open | 3 (excluded from the win rate) | held throughout |
| Sharpe (rf=0, √365) | 0.63 | 0.62 |
| Time in market | 53.8% | 100% |
| Ending equity | 31,235 USDT | 25,903 USDT |

The drawdown is still severe. The Sharpe ratio is almost the same as buy-and-hold. The win rate rests on 18 trades and is unstable.

The single-asset rows use different windows and must not be added to the book above:

- Bitcoin, 2018-03-05 through 2026-11-30: strategy +226.55%, buy-and-hold +416.92%. The strategy did not beat holding. Drawdown −66.81% / −76.63%. 5 wins out of 9 closed trades, plus 1 open trade.
- Ethereum, same window: strategy +130.99%, buy-and-hold +91.90%. Drawdown −78.96% / −90.14%. 5/9, plus 1 open trade.
- Solana, 2021-02-27 through 2026-11-30: strategy +633.55%, buy-and-hold +433.34%. Drawdown −78.48% / −96.27%. 2/6, plus 1 open trade.

## How to run

The committed CSV files reproduce the report without a network connection.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest backtest.test_engine
python -m backtest.run
npm install
npm run dev
```

Open [http://127.0.0.1:47231](http://127.0.0.1:47231). The page reads `public/backtest.json`.

To refresh the public prices and rebuild (network required, no key):

```bash
source .venv/bin/activate
python -m backtest.download
python -m backtest.run
```

`./scripts/reproduce.sh` does the same. Pass `--download` to refresh the archive first. If Binance later revises a historical file, the CSV sha256 will no longer match `data/manifest.json`, and `backtest.run` will refuse to mix them.

Static export:

```bash
npm run build
```

The site is written to `out/`. Serve that directory with any static file server. Do not open it with `file://`; the asset paths will not resolve.

That local build has no path prefix, so `out/` is still served from the site root. GitHub Pages runs the same `npm run build` with `GITHUB_PAGES=true`, which sets `basePath` and `assetPrefix` to `/sma-crossover-backtest` and turns on `trailingSlash`. The published report is [https://bushidaomeidan-dev.github.io/sma-crossover-backtest/](https://bushidaomeidan-dev.github.io/sma-crossover-backtest/).

## Disclaimer

Every result in this repository is a historical backtest and simulation, for study and for showing the method. It is not investment advice and not an offer to buy or sell. Past performance does not predict future returns. There is no exchange account, no trading key, no order placement, and no live trading.

## Layout

- `backtest/config.py`: parameters fixed before the run
- `backtest/download.py`: daily bars from the public archive only
- `backtest/engine.py`: backtest that fills on the next open
- `backtest/run.py`: writes `public/backtest.json`
- `backtest/test_engine.py`: locks the rule that a bar's own close cannot fill that same bar
- `data/raw/`: committed daily bars
- `data/manifest.json`: file checksums
