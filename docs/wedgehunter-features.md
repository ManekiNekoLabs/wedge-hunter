# WedgeHunter Build Summary

## Overview

WedgeHunter is a production-oriented, autonomous Python scanner that identifies pre-breakout falling wedge setups with bullish Fair Value Gaps (FVGs) across both 4H and Daily timeframes. It includes scheduled scanning, a Streamlit dashboard, CSV export, and Telegram summary notifications.

## Core Features

- Autonomous scanning every 4 hours via APScheduler.
- Multi-timeframe scanning on both `4h` and `1d`.
- Pre-breakout falling wedge detection (price below/touching upper wedge line).
- Bullish FVG detection near the lower wedge boundary.
- Composite scoring engine producing an `Overall Score (0-100)`.
- Built for long-running operation (service-style runner loop with logging).

## Required Indicator Features Implemented

- **UT Bot-style bullish condition**
  - Uses ATR-based trailing stop behavior with EMA confirmation.
- **RSI divergence (positive/bullish)**
  - Detects bullish divergence from recent price lows vs RSI lows.
- **RSI curl-up primary filter**
  - Enforces rising RSI from oversold region (<30) toward 35+ in recent bars.
- **Volume contraction within wedge context**
  - Flags setups with contracting recent rolling volume.

## Optional Filter Features (Config Toggle)

- MACD bullish alignment filter.
- Stochastic bullish crossover under 30 filter.
- ADX below 25 filter.
- All optional filters are toggled via `config.json`.

## Data & Market Metadata Features

- Primary OHLCV source: Polygon.io aggregates API.
- Automatic fallback source: yfinance.
- Timeframe-aware retrieval and resampling (including 4H construction when needed).
- Instrument metadata enrichment:
  - Company name
  - Sector
  - Market cap
  - Average daily volume
  - Split history flag
  - Short interest percentage
- Penny stock logic with configurable threshold and exclusion.

## Dashboard Features (Streamlit)

- Interactive, clean dashboard (`dashboard.py`).
- Required output table fields included:
  - Company Name
  - Ticker (clickable TradingView link)
  - Sector
  - Market Cap
  - Current Price
  - Is Penny Stock
  - Recent Split History
  - Recent Secondary Offering
  - Avg Daily Volume
  - Timeframe
  - % to Upper Wedge Line
  - Overall Score (0-100)
  - Nearest Bullish FVG Target
  - Projected Measured-Move Target
  - RSI Value + Curl-Up Status
  - UT Bot Status
  - Volume Trend
  - RSI Divergence Flag
  - Short Interest %
  - Date Detected
- Built-in top filters:
  - Score threshold
  - Timeframe selection
  - Sector selection
  - Exclude penny stocks toggle
- Row color coding:
  - Green for score > 80
  - Yellow for score 70-80
- One-click CSV export from the dashboard.
- Manual "Run Scan Now" button.

## Telegram Notification Features

- Daily Telegram summary job.
- Sends top 8-10 setups (top 10 cap in implementation) sorted by score.
- Includes concise per-setup details (ticker/timeframe, score, RSI, distance to wedge line, FVG target).
- Controlled by `telegram.enabled`, token, chat ID, and daily UTC hour in config.

## Autonomous Runtime Features

- Main service entrypoint: `autonomous_runner.py`.
- 4-hour recurring scan schedule.
- Daily summary schedule.
- Immediate scan on startup.
- Continuous background loop suitable for 24/7 execution.
- Logging:
  - Console logging
  - File logging to `logs/wedgehunter.log`

## Configuration Features

- `config.example.json` template provided.
- Active runtime config in `config.json`.
- Configurable sections:
  - `scanner` (universe, timeframes, thresholds, min score)
  - `data` (Polygon key, fallback behavior)
  - `filters` (optional technical confirmations)
  - `telegram` (bot + schedule)
  - `schedule` (scan interval)
  - `runtime` (output dir, log level)

## Output Artifacts

- Scanner results CSV written to: `output/wedgehunter_results.csv`
- Dashboard CSV export download from UI.
- Runtime logs written to: `logs/wedgehunter.log`

## Project Files Added

- `autonomous_runner.py`
- `dashboard.py`
- `requirements.txt`
- `config.example.json`
- `config.json`
- `wedgehunter/__init__.py`
- `wedgehunter/config.py`
- `wedgehunter/data.py`
- `wedgehunter/indicators.py`
- `wedgehunter/patterns.py`
- `wedgehunter/scoring.py`
- `wedgehunter/scanner.py`
- `wedgehunter/notify.py`

## Run Commands

- Install dependencies:
  - `pip install -r requirements.txt`
- Start autonomous scanner:
  - `python autonomous_runner.py`
- Start dashboard:
  - `streamlit run dashboard.py --server.port 8501`
