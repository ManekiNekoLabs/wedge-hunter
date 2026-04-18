from __future__ import annotations

import logging
import random
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import pandas as pd
import requests
import yfinance as yf

from wedgehunter.exceptions import NoBarsForTicker
from wedgehunter.skip_list import load_merged_skip_set


TIMEFRAME_TO_POLYGON = {"4h": "hour", "1d": "day"}
TIMEFRAME_TO_MULTIPLIER = {"4h": 4, "1d": 1}
TIMEFRAME_TO_YF_INTERVAL = {"4h": "1h", "1d": "1d"}


@dataclass(slots=True)
class InstrumentMeta:
    company_name: str
    sector: str
    market_cap: float | None
    avg_daily_volume: float | None
    split_history: str
    recent_secondary_offering: str
    short_interest_pct: float | None


class MarketDataClient:
    def __init__(self, data_cfg: dict[str, Any], scanner_cfg: dict[str, Any]) -> None:
        self.polygon_key = data_cfg.get("polygon_api_key", "")
        self.base_url = data_cfg.get("polygon_base_url", "https://api.polygon.io")
        self.yfinance_fallback = bool(data_cfg.get("yfinance_fallback", True))
        self.history_bars = int(scanner_cfg.get("history_bars", 450))
        self._session = requests.Session()
        self._polygon_max_retries = int(data_cfg.get("polygon_max_retries", 8))
        self._polygon_base_backoff = float(data_cfg.get("polygon_base_backoff_seconds", 1.0))
        self._polygon_max_backoff = float(data_cfg.get("polygon_max_backoff_seconds", 120.0))
        self._request_timeout = float(data_cfg.get("request_timeout_seconds", 60))
        # Pace ~10–12 req/s max before jitter; tune via config if you still see 429s.
        self._polygon_min_interval = float(data_cfg.get("polygon_min_request_interval_seconds", 0.08))
        self._polygon_interval_jitter = float(data_cfg.get("polygon_request_jitter_seconds", 0.02))
        self._log_polygon_requests = bool(data_cfg.get("log_polygon_requests", True))

    def resolve_universe(self, scanner_cfg: dict[str, Any]) -> list[str]:
        mode = scanner_cfg.get("universe_mode", "manual")
        if mode == "manual":
            manual = scanner_cfg.get("universe", [])
            out = sorted({str(t).upper() for t in manual})
            skip = load_merged_skip_set(scanner_cfg)
            return [t for t in out if t not in skip]

        if not self.polygon_key:
            logging.warning("Universe mode is '%s' but polygon_api_key is missing. Falling back to manual universe.", mode)
            manual = scanner_cfg.get("universe", [])
            out = sorted({str(t).upper() for t in manual})
            skip = load_merged_skip_set(scanner_cfg)
            return [t for t in out if t not in skip]

        tickers: set[str] = set()
        if scanner_cfg.get("include_us_stocks", True):
            for exchange in scanner_cfg.get("stock_exchanges", ["XNAS", "XNYS"]):
                tickers.update(self._fetch_polygon_tickers(market="stocks", exchange=exchange))
        if scanner_cfg.get("include_crypto", True):
            tickers.update(self._fetch_polygon_tickers(market="crypto", exchange=None))

        max_size = scanner_cfg.get("max_universe_size")
        all_tickers = sorted(tickers)
        skip = load_merged_skip_set(scanner_cfg)
        if skip:
            before = len(all_tickers)
            all_tickers = [t for t in all_tickers if t.upper() not in skip]
            logging.info("Universe skip/blacklist applied: %s -> %s tickers", before, len(all_tickers))
        if isinstance(max_size, int) and max_size > 0:
            all_tickers = all_tickers[:max_size]
        logging.info("Resolved universe size: %s tickers", len(all_tickers))
        return all_tickers

    def get_ohlcv(self, ticker: str, timeframe: str) -> pd.DataFrame:
        polygon_error: BaseException | None = None
        if self.polygon_key:
            try:
                return self._fetch_polygon_ohlcv(ticker, timeframe)
            except NoPolygonBarsError as exc:
                polygon_error = exc
                logging.debug("Polygon has no bars for %s (%s)", ticker, timeframe)
            except requests.HTTPError as exc:
                polygon_error = exc
                status = getattr(exc.response, "status_code", None)
                if status not in (404, 429) and status is not None:
                    logging.warning("Polygon HTTP error for %s (%s): %s", ticker, timeframe, exc)
            except requests.RequestException as exc:
                polygon_error = exc
                logging.warning("Polygon request error for %s (%s): %s", ticker, timeframe, exc)
            except ValueError as exc:
                polygon_error = exc
                logging.debug("Polygon parse/no-data for %s (%s): %s", ticker, timeframe, exc)

        if self.yfinance_fallback:
            try:
                return self._fetch_yfinance_ohlcv(ticker, timeframe)
            except Exception as yf_exc:  # noqa: BLE001
                logging.debug("yfinance failed for %s (%s): %s", ticker, timeframe, yf_exc)
                raise NoBarsForTicker(f"{ticker} {timeframe}: no OHLCV from Polygon or yfinance") from (
                    polygon_error or yf_exc
                )

        if polygon_error:
            raise NoBarsForTicker(f"{ticker} {timeframe}: Polygon failed and yfinance fallback disabled") from polygon_error
        raise RuntimeError("No market data source available")

    def get_instrument_meta(self, ticker: str) -> InstrumentMeta:
        if ticker.startswith("X:"):
            return InstrumentMeta(
                company_name=ticker,
                sector="Crypto",
                market_cap=None,
                avg_daily_volume=None,
                split_history="No",
                recent_secondary_offering="N/A",
                short_interest_pct=None,
            )

        yf_symbol = _to_yf_symbol(ticker)
        yf_ticker = yf.Ticker(yf_symbol)
        try:
            info = yf_ticker.info or {}
        except Exception:  # noqa: BLE001
            info = {}
        company_name = info.get("shortName", ticker)
        sector = info.get("sector", "Unknown")
        market_cap = _as_float(info.get("marketCap"))
        avg_daily_volume = _as_float(info.get("averageVolume"))
        split_history = "Yes" if getattr(yf_ticker, "splits", pd.Series(dtype=float)).shape[0] > 0 else "No"
        offering_flag = "Unknown"
        short_interest_pct = _as_float(info.get("shortPercentOfFloat"))
        return InstrumentMeta(
            company_name=company_name,
            sector=sector,
            market_cap=market_cap,
            avg_daily_volume=avg_daily_volume,
            split_history=split_history,
            recent_secondary_offering=offering_flag,
            short_interest_pct=(short_interest_pct * 100.0) if short_interest_pct and short_interest_pct < 1 else short_interest_pct,
        )

    def _fetch_polygon_ohlcv(self, ticker: str, timeframe: str) -> pd.DataFrame:
        timespan = TIMEFRAME_TO_POLYGON[timeframe]
        multiplier = TIMEFRAME_TO_MULTIPLIER[timeframe]
        end = datetime.now(timezone.utc).date().isoformat()
        start = "2020-01-01"
        url = f"{self.base_url}/v2/aggs/ticker/{ticker}/range/{multiplier}/{timespan}/{start}/{end}"
        params = {"apiKey": self.polygon_key, "limit": self.history_bars * 2}
        response = self._polygon_get(url, params=params)
        if response.status_code == 404:
            raise NoPolygonBarsError(f"No Polygon ticker or route for {ticker}")
        response.raise_for_status()
        payload = response.json()
        rows = payload.get("results", [])
        if not rows:
            raise NoPolygonBarsError(f"No Polygon aggregate bars for {ticker} {timeframe}")
        df = pd.DataFrame(rows)
        df["datetime"] = pd.to_datetime(df["t"], unit="ms", utc=True)
        df = df.rename(columns={"o": "open", "h": "high", "l": "low", "c": "close", "v": "volume"})
        df = df[["datetime", "open", "high", "low", "close", "volume"]].set_index("datetime")
        return df.tail(self.history_bars)

    def _fetch_yfinance_ohlcv(self, ticker: str, timeframe: str) -> pd.DataFrame:
        yf_symbol = _to_yf_symbol(ticker)
        interval = TIMEFRAME_TO_YF_INTERVAL[timeframe]
        period = "2y" if timeframe == "1d" else "1y"
        df = yf.download(yf_symbol, period=period, interval=interval, progress=False, auto_adjust=False)
        if df.empty:
            raise ValueError(f"No yfinance data for {ticker} {timeframe}")
        df = _flatten_yfinance_columns(df)
        if timeframe == "4h":
            df = (
                df.resample("4h")
                .agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
                .dropna()
            )
        else:
            df = df.rename(columns=str.lower)
        df.index = pd.to_datetime(df.index, utc=True)
        for col in ("open", "high", "low", "close", "volume"):
            if col not in df.columns:
                raise ValueError(f"yfinance missing column {col} for {ticker}")
        return df[["open", "high", "low", "close", "volume"]].tail(self.history_bars)

    def _fetch_polygon_tickers(self, market: str, exchange: str | None) -> set[str]:
        endpoint = f"{self.base_url}/v3/reference/tickers"
        params: dict[str, Any] = {
            "market": market,
            "active": "true",
            "limit": 1000,
            "apiKey": self.polygon_key,
        }
        if market == "stocks":
            params["type"] = "CS"
        if exchange:
            params["exchange"] = exchange

        out: set[str] = set()
        next_url: str | None = endpoint
        while next_url:
            response = self._polygon_get(
                next_url,
                params=params if next_url == endpoint else None,
            )
            response.raise_for_status()
            payload = response.json()
            for item in payload.get("results", []):
                ticker = item.get("ticker")
                if ticker:
                    out.add(str(ticker).upper())
            next_url = payload.get("next_url")
            if next_url:
                next_url = f"{next_url}&apiKey={self.polygon_key}"
        logging.info("Fetched %s %s tickers (exchange=%s)", len(out), market, exchange or "all")
        return out

    def _polygon_get(self, url: str, params: dict[str, Any] | None = None) -> requests.Response:
        last_exc: BaseException | None = None
        for attempt in range(self._polygon_max_retries):
            try:
                if self._log_polygon_requests:
                    logging.info("Polygon REST %s", _format_polygon_request_for_log(url, params))
                response = self._session.get(url, params=params, timeout=self._request_timeout)
                if response.status_code == 429:
                    wait = _retry_wait_seconds(response, attempt, self._polygon_base_backoff, self._polygon_max_backoff)
                    logging.warning(
                        "Polygon 429 Too Many Requests; backing off %.1fs (attempt %s/%s)",
                        wait,
                        attempt + 1,
                        self._polygon_max_retries,
                    )
                    time.sleep(wait)
                    continue
                if response.status_code in (502, 503, 504):
                    wait = min(self._polygon_max_backoff, self._polygon_base_backoff * (2**attempt))
                    logging.warning(
                        "Polygon %s; retry in %.1fs (attempt %s/%s)",
                        response.status_code,
                        wait,
                        attempt + 1,
                        self._polygon_max_retries,
                    )
                    time.sleep(wait)
                    continue
                if self._polygon_min_interval > 0 or self._polygon_interval_jitter > 0:
                    delay = self._polygon_min_interval + random.uniform(0.0, max(0.0, self._polygon_interval_jitter))
                    time.sleep(delay)
                return response
            except requests.Timeout as exc:
                last_exc = exc
                wait = min(self._polygon_max_backoff, self._polygon_base_backoff * (2**attempt))
                logging.warning(
                    "Polygon request timeout; retry in %.1fs (attempt %s/%s)",
                    wait,
                    attempt + 1,
                    self._polygon_max_retries,
                )
                time.sleep(wait)
        if last_exc:
            raise last_exc
        raise requests.HTTPError("Polygon request failed after retries")


class NoPolygonBarsError(ValueError):
    """Polygon returned no usable aggregate bars for this symbol/timeframe."""


def _format_polygon_request_for_log(url: str, params: dict[str, Any] | None) -> str:
    """Safe one-line summary for console (no API keys). Massive/Polygon-compatible paths."""
    redacted_url = re.sub(r"(?i)(api[keyK]ey=)[^&\s]+", r"\1***", url)
    if not params:
        return redacted_url
    safe = {k: ("***" if str(k).lower() == "apikey" else v) for k, v in params.items()}
    return f"{redacted_url} params={safe}"


def _retry_wait_seconds(
    response: requests.Response,
    attempt: int,
    base_backoff: float,
    max_backoff: float,
) -> float:
    header = response.headers.get("Retry-After")
    if header:
        try:
            return min(max_backoff, float(header))
        except ValueError:
            pass
    exp = base_backoff * (2**attempt) + random.uniform(0, 0.5)
    return min(max_backoff, exp)


def _flatten_yfinance_columns(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if isinstance(out.columns, pd.MultiIndex):
        out.columns = out.columns.get_level_values(0)
    out = out.rename(columns=str.lower)
    return out


def _as_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _to_yf_symbol(ticker: str) -> str:
    if ticker.startswith("X:") and len(ticker) >= 7:
        pair = ticker[2:]
        return f"{pair[:-3]}-{pair[-3:]}"
    return ticker

