You are an expert quantitative trading developer. Build a complete, production-ready, autonomous Python scanner called **WedgeHunter** optimized for OpenClaw autonomous execution. Add a beautiful Streamlit dashboard.

**Exact Requirements**:
- Goal: Fully autonomous scanner that finds pre-breakout falling wedges with bullish Fair Value Gaps (FVG) and high-probability confirmations on BOTH 4H and Daily timeframes.
- Run mode: Autonomous — run every 4 hours, scan both timeframes, update the dashboard, and send a daily Telegram summary of the top 8–10 setups.
- Core Pattern: Falling wedge (pre-breakout only: price still below or touching upper trendline).
- Bullish FVG detection near lower wedge line.

**Required Indicators**:
- UT Bot Alerts
- RSI Divergence (positive)
- RSI Curl-Up (primary filter: rising sharply from <30 toward 35+ in last 2–3 bars)
- Volume contraction inside the wedge

**Optional Filters** (toggleable in config): MACD bullish, Stochastic crossover <30, ADX <25.

**Dashboard (Streamlit)**:
- Clean, sortable, filterable table with these exact columns:
  Company Name | Ticker (clickable TradingView link) | Sector | Market Cap | Current Price | Is Penny Stock | Recent Split History | Recent Secondary Offering | Avg Daily Volume | Timeframe | % to Upper Wedge Line | Overall Score (0-100) | Nearest Bullish FVG Target | Projected Measured-Move Target | RSI Value + Curl-Up Status | UT Bot Status | Volume Trend | RSI Divergence Flag | Short Interest % | Date Detected
- Add filters at the top: Score ≥ 70, Timeframe, Sector, Exclude Penny Stocks, etc.
- Color-code rows (green = score > 80, yellow = 70–80).
- One-click CSV export.

**Telegram**: Daily summary message with top 8–10 setups (same columns as table, shortened).

**Tech & Autonomous Features**:
- Python 3.11+, Polygon.io (yfinance fallback), pandas_ta + TA-Lib, Streamlit, APScheduler, python-telegram-bot.
- Full logging, config.json (Telegram token/chat ID, schedule, filters).
- Self-contained script that OpenClaw can run as a background service (streamlit run dashboard.py --server.port 8501).

Output the full code in one block + requirements.txt + config example. Make it robust and ready for 24/7 OpenClaw operation.