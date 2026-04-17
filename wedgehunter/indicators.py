from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import pandas_ta as ta


@dataclass(slots=True)
class IndicatorSignals:
    ut_bot_bullish: bool
    rsi_value: float
    rsi_curl_up: bool
    rsi_divergence_bullish: bool
    volume_contracting: bool
    macd_bullish: bool
    stoch_bullish_under_30: bool
    adx_below_25: bool
    volume_trend_label: str


def enrich_indicators(df: pd.DataFrame) -> pd.DataFrame:
    enriched = df.copy()
    enriched["rsi"] = ta.rsi(enriched["close"], length=14)
    macd = ta.macd(enriched["close"], fast=12, slow=26, signal=9)
    if macd is not None and not macd.empty:
        enriched["macd"] = macd.iloc[:, 0]
        enriched["macd_signal"] = macd.iloc[:, 2]
    stoch = ta.stoch(enriched["high"], enriched["low"], enriched["close"], k=14, d=3)
    if stoch is not None and not stoch.empty:
        enriched["stoch_k"] = stoch.iloc[:, 0]
        enriched["stoch_d"] = stoch.iloc[:, 1]
    adx = ta.adx(enriched["high"], enriched["low"], enriched["close"], length=14)
    if adx is not None and not adx.empty:
        enriched["adx"] = adx.iloc[:, 0]
    atr = ta.atr(enriched["high"], enriched["low"], enriched["close"], length=10)
    atr_series = _first_series_from_ta(atr)
    if atr_series is not None:
        enriched["atr"] = atr_series
    else:
        enriched["atr"] = (enriched["high"] - enriched["low"]).rolling(10).mean()
    enriched["ema"] = ta.ema(enriched["close"], length=21)
    enriched["ut_stop"] = enriched["close"] - (1.0 * enriched["atr"])
    return enriched


def compute_signals(df: pd.DataFrame) -> IndicatorSignals:
    close = df["close"]
    low = df["low"]
    vol = df["volume"]
    rsi = df["rsi"]

    ut_bot_bullish = bool(close.iloc[-1] > df["ut_stop"].iloc[-1] and close.iloc[-1] > df["ema"].iloc[-1])
    rsi_value = float(rsi.iloc[-1]) if not np.isnan(rsi.iloc[-1]) else 0.0
    recent_rsi = rsi.tail(3).dropna()
    rsi_curl_up = bool(
        len(recent_rsi) >= 3
        and recent_rsi.iloc[0] < 30
        and (recent_rsi.iloc[-1] - recent_rsi.iloc[0]) >= 5
        and recent_rsi.iloc[-1] >= 35
    )
    rsi_divergence = _detect_bullish_rsi_divergence(low, rsi)
    volume_contracting = bool(vol.tail(30).rolling(5).mean().dropna().is_monotonic_decreasing)
    macd_bullish = bool(df.get("macd", pd.Series([0])).iloc[-1] > df.get("macd_signal", pd.Series([0])).iloc[-1])
    stoch_bullish = bool(
        df.get("stoch_k", pd.Series([100])).iloc[-1] > df.get("stoch_d", pd.Series([100])).iloc[-1]
        and df.get("stoch_k", pd.Series([100])).iloc[-1] < 30
    )
    adx_below_25 = bool(df.get("adx", pd.Series([100])).iloc[-1] < 25)
    volume_trend_label = "Contracting" if volume_contracting else "Not contracting"

    return IndicatorSignals(
        ut_bot_bullish=ut_bot_bullish,
        rsi_value=rsi_value,
        rsi_curl_up=rsi_curl_up,
        rsi_divergence_bullish=rsi_divergence,
        volume_contracting=volume_contracting,
        macd_bullish=macd_bullish,
        stoch_bullish_under_30=stoch_bullish,
        adx_below_25=adx_below_25,
        volume_trend_label=volume_trend_label,
    )


def _first_series_from_ta(obj: pd.DataFrame | pd.Series | None) -> pd.Series | None:
    if obj is None:
        return None
    if isinstance(obj, pd.Series):
        return obj
    if isinstance(obj, pd.DataFrame) and not obj.empty:
        return obj.iloc[:, 0]
    return None


def _detect_bullish_rsi_divergence(price_low: pd.Series, rsi: pd.Series) -> bool:
    recent_lows = price_low.tail(50)
    recent_rsi = rsi.tail(50)
    if recent_lows.isna().all() or recent_rsi.isna().all():
        return False
    pivot_1 = recent_lows.iloc[:-10].idxmin() if len(recent_lows) > 20 else recent_lows.idxmin()
    pivot_2 = recent_lows.idxmin()
    if pivot_1 == pivot_2:
        return False
    return bool(recent_lows.loc[pivot_2] < recent_lows.loc[pivot_1] and recent_rsi.loc[pivot_2] > recent_rsi.loc[pivot_1])

