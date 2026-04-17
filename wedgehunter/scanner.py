from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from wedgehunter.config import ensure_output_dir
from wedgehunter.data import MarketDataClient
from wedgehunter.exceptions import NoBarsForTicker
from wedgehunter.indicators import compute_signals, enrich_indicators
from wedgehunter.patterns import detect_bullish_fvg, detect_falling_wedge
from wedgehunter.scoring import calculate_score


RESULTS_CSV_NAME = "wedgehunter_results.csv"


def run_scan(config: dict[str, Any]) -> pd.DataFrame:
    scanner_cfg = config["scanner"]
    filters_cfg = config["filters"]
    output_dir = ensure_output_dir(config)
    data_client = MarketDataClient(config["data"], scanner_cfg)
    universe = data_client.resolve_universe(scanner_cfg)
    if not universe:
        logging.warning("Universe is empty. Check scanner.universe settings.")
        _save_results(pd.DataFrame(), output_dir)
        return pd.DataFrame()

    skip_path = Path(scanner_cfg.get("skip_tickers_file", str(output_dir / "skip_tickers.txt")))
    skip_tickers = _load_skip_tickers(skip_path)
    if skip_tickers:
        before = len(universe)
        universe = [t for t in universe if t.upper() not in skip_tickers]
        logging.info("Skip list %s: removed %s tickers (%s remaining)", skip_path, before - len(universe), len(universe))

    rows: list[dict[str, Any]] = []

    for ticker in universe:
        ticker_had_any_bars = False
        for timeframe in scanner_cfg["timeframes"]:
            try:
                df = data_client.get_ohlcv(ticker=ticker, timeframe=timeframe)
                ticker_had_any_bars = True
                df = enrich_indicators(df)
                wedge = detect_falling_wedge(df)
                if not wedge.is_valid or not wedge.pre_breakout:
                    continue
                fvg = detect_bullish_fvg(df, lower_line_price=wedge.lower_line_price)
                signals = compute_signals(df)
                if not signals.rsi_curl_up:
                    continue
                score = calculate_score(wedge=wedge, fvg=fvg, signals=signals, optional_filters=filters_cfg)
                if score < scanner_cfg["min_score"]:
                    continue

                meta = data_client.get_instrument_meta(ticker)
                last = df.iloc[-1]
                price = float(last["close"])
                is_penny = price < scanner_cfg.get("penny_stock_threshold", 5.0)
                if scanner_cfg.get("exclude_penny_stocks", True) and is_penny:
                    continue

                projected_move = wedge.upper_line_price + (wedge.upper_line_price - wedge.lower_line_price)
                tradingview = f"https://www.tradingview.com/symbols/{ticker}/"
                rows.append(
                    {
                        "Company Name": meta.company_name,
                        "Ticker": ticker,
                        "Ticker (clickable TradingView link)": tradingview,
                        "Sector": meta.sector,
                        "Market Cap": meta.market_cap,
                        "Current Price": round(price, 4),
                        "Is Penny Stock": is_penny,
                        "Recent Split History": meta.split_history,
                        "Recent Secondary Offering": meta.recent_secondary_offering,
                        "Avg Daily Volume": meta.avg_daily_volume,
                        "Timeframe": timeframe,
                        "% to Upper Wedge Line": round(wedge.pct_to_upper_line, 3),
                        "Overall Score (0-100)": int(score),
                        "Nearest Bullish FVG Target": round(fvg.target_price, 4) if fvg.found else None,
                        "Projected Measured-Move Target": round(projected_move, 4),
                        "RSI Value + Curl-Up Status": f"{signals.rsi_value:.2f} | curl_up={signals.rsi_curl_up}",
                        "UT Bot Status": "Bullish" if signals.ut_bot_bullish else "Neutral/Bearish",
                        "Volume Trend": signals.volume_trend_label,
                        "RSI Divergence Flag": signals.rsi_divergence_bullish,
                        "Short Interest %": meta.short_interest_pct,
                        "Date Detected": datetime.now(timezone.utc).isoformat(),
                    }
                )
            except NoBarsForTicker as exc:
                logging.debug("No market data, skipping %s %s: %s", ticker, timeframe, exc)
                continue
            except Exception as exc:  # noqa: BLE001
                logging.exception("Scan error for %s %s: %s", ticker, timeframe, exc)
        if not ticker_had_any_bars and scanner_cfg.get("persist_skip_tickers", True):
            _append_skip_ticker(skip_path, ticker)

    results = pd.DataFrame(rows)
    if not results.empty:
        results = results.sort_values("Overall Score (0-100)", ascending=False)
    _save_results(results, output_dir)
    return results


def _save_results(results: pd.DataFrame, output_dir: Path) -> None:
    csv_path = output_dir / RESULTS_CSV_NAME
    results.to_csv(csv_path, index=False)
    logging.info("Saved scan results: %s", csv_path)


def _load_skip_tickers(path: Path) -> set[str]:
    if not path.exists():
        return set()
    lines = path.read_text(encoding="utf-8").splitlines()
    return {line.strip().upper() for line in lines if line.strip() and not line.strip().startswith("#")}


def _append_skip_ticker(path: Path, ticker: str) -> None:
    ticker_u = ticker.strip().upper()
    if not ticker_u:
        return
    existing = _load_skip_tickers(path)
    if ticker_u in existing:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(f"{ticker_u}\n")

