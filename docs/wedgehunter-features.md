# WedgeHunter Build Summary

## Overview

WedgeHunter is a production-oriented, autonomous Python scanner that identifies pre-breakout falling wedge setups with bullish Fair Value Gaps (FVGs) on configurable timeframes (e.g. `4h`, `1d`). It includes scheduled scanning, a Streamlit dashboard, CSV export, and optional Telegram summary notifications.

## Core Features

- Autonomous scanning on a configurable interval (default **every 4 hours**) via APScheduler.
- Multi-timeframe scanning; timeframes are listed in `config.json` (`scanner.timeframes`).
- Pre-breakout falling wedge detection (price below/touching upper wedge line).
- Bullish FVG detection near the lower wedge boundary.
- Composite scoring engine producing an `Overall Score (0-100)`.
- Built for long-running operation (service-style runner loop with logging).

## Universe & Symbol Lists

- **`universe_mode: "manual"`** — scan only symbols in `scanner.universe`.
- **`universe_mode: "all_markets"`** — build the list from Polygon’s **reference tickers** API:
  - **`include_us_stocks`** + **`stock_exchanges`** (e.g. `XNAS`, `XNYS`) for common stock types (`CS`).
  - **`include_crypto`** — optional crypto universe (often disabled to reduce noise and rate limits).
  - **`max_universe_size`** — optional cap after sorting (limits runtime and API usage).
- **Skip / blacklist** (merged before scanning):
  - **`skip_tickers_file`** — default `output/skip_tickers.txt`; tickers with **no OHLCV on any configured timeframe** (after Polygon + optional yfinance) can be **appended automatically** when **`persist_skip_tickers`** is true.
  - **`extra_blacklist_files`** — optional list of additional one-ticker-per-line files (manual “never scan” lists, `#` comments allowed).
- Skip lists are applied during universe resolution and again in the scan loop so dead symbols are not retried every run.

## Required Indicator Features Implemented

- **UT Bot-style bullish condition**
  - ATR-based trailing stop behavior with EMA confirmation.
- **RSI divergence (positive/bullish)**
  - Bullish divergence from recent price lows vs RSI lows.
- **RSI curl-up primary filter**
  - Rising RSI from oversold (&lt;30) toward 35+ in recent bars.
- **Volume contraction within wedge context**
  - Contracting recent rolling volume.

## Optional Filter Features (Config Toggle)

- MACD bullish alignment.
- Stochastic bullish crossover under 30.
- ADX below 25.
- Toggled via `config.json` → `filters`.

## Data & Market Metadata Features

- **Primary OHLCV**: Polygon-compatible REST aggregates (`data.polygon_base_url`, typically `https://api.polygon.io`; Massive.com uses the same API patterns).
- **Resilience**: Retries with backoff on **429**, **502/503/504**, and **timeouts**; optional pacing between successful requests (**`polygon_min_request_interval_seconds`**, **`polygon_request_jitter_seconds`**) to reduce rate limiting.
- **Fallback**: yfinance when Polygon has no bars or fails (configurable via **`yfinance_fallback`**).
- **Request visibility**: When **`log_polygon_requests`** is true, each Polygon GET is logged at INFO with **API keys redacted**.
- Timeframe-aware retrieval and resampling (including 4H built from hourly data when using yfinance).
- **Instrument metadata** (stocks via yfinance): company name, sector, market cap, average volume, split flag, short interest; crypto symbols use a lightweight placeholder without Yahoo calls.
- **yfinance noise**: Third-party loggers (e.g. yfinance, urllib3) can be quieted via `wedgehunter/quiet_loggers.py` so “delisted” spam does not flood the console.
- Penny stock threshold and optional exclusion.

## Dashboard Features (Streamlit)

- Interactive dashboard (`dashboard.py`).
- Table columns as specified in the original spec (company, ticker / TradingView link, sector, scores, FVG targets, RSI/UT/volume flags, etc.).
- Filters: score threshold (**dashboard-only**; does not change scan logic), timeframe, sector, exclude penny stocks.
- Row highlights: green **score &gt; 80**, yellow **70–80** (inclusive).
- One-click CSV export.
- **Run Scan Now** — runs a full `run_scan` immediately (same pipeline as the autonomous runner’s scan job).
- **Auto-refresh**: page meta refresh every **5 minutes** so results updated by the runner appear without a manual browser refresh.

## Telegram Notification Features

- Daily Telegram summary (cron hour UTC in config).
- Top setups (up to 10) sorted by score; message body is shortened.
- Controlled by `telegram.enabled`, bot token, chat ID, and `daily_summary_hour_utc`.

## Autonomous Runtime Features

- Entrypoint: **`autonomous_runner.py`**.
- **First run**: On startup, one **full scan runs to completion** (blocking). That is when bulk Polygon REST usage occurs.
- **Between scans**: The process sleeps; **no REST calls** to Polygon/Massive until the **next scheduled interval** (`schedule.scan_every_hours`) unless you trigger **Run Scan Now** on the dashboard.
- After the initial scan, logs include **when the next automatic scan** is scheduled (APScheduler).
- Interval scan job + daily Telegram job; logging to console and **`logs/wedgehunter.log`**.
- **Scan progress**: Optional periodic INFO lines (`scanner.scan_progress_log_every`, default every 250 tickers).

## Configuration Features

- **`config.example.json`** template; active settings in **`config.json`**.
- Major sections:
  - **`scanner`** — universe mode, exchanges, crypto on/off, timeframes, `min_score`, penny rules, skip/blacklist paths, `persist_skip_tickers`, `scan_progress_log_every`.
  - **`data`** — API key, base URL, yfinance fallback, retry/backoff, pacing/jitter, timeouts, **`log_polygon_requests`**.
  - **`filters`** — optional technical toggles.
  - **`telegram`** — bot and daily summary time.
  - **`schedule`** — `scan_every_hours` (how often a new full scan runs after the previous one finished and the scheduler fires).
  - **`runtime`** — `output_dir`, `log_level`.

## Output Artifacts

- **`output/wedgehunter_results.csv`** — latest scan results for the dashboard.
- **`output/skip_tickers.txt`** — auto-grown list of symbols with no usable data (when persistence is enabled); editable.
- **`logs/wedgehunter.log`** — full run log (treat as sensitive if API URLs were ever logged; keys should be redacted in newer builds).

## Project Layout (main modules)

- `autonomous_runner.py` — scheduler + initial scan.
- `dashboard.py` — Streamlit UI.
- `requirements.txt`
- `config.example.json`, `config.json`
- `wedgehunter/config.py` — load config, output dir.
- `wedgehunter/data.py` — Polygon + yfinance, pacing, retries, universe resolution.
- `wedgehunter/indicators.py` — indicators and signals.
- `wedgehunter/patterns.py` — wedge + FVG.
- `wedgehunter/scoring.py`
- `wedgehunter/scanner.py` — main scan loop and CSV write.
- `wedgehunter/notify.py` — Telegram.
- `wedgehunter/exceptions.py` — `NoBarsForTicker` and related.
- `wedgehunter/skip_list.py` — load/append skip and blacklist files.
- `wedgehunter/quiet_loggers.py` — reduce third-party log noise.

## Run Commands

- Install dependencies:
  - `pip install -r requirements.txt`
- Start autonomous scanner:
  - `python autonomous_runner.py`
- Start dashboard (Windows-friendly):
  - `python -m streamlit run dashboard.py --server.port 8501 --server.headless true --browser.gatherUsageStats false`
