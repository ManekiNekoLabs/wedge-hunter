from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(slots=True)
class WedgePattern:
    is_valid: bool
    pre_breakout: bool
    upper_line_price: float
    lower_line_price: float
    pct_to_upper_line: float


@dataclass(slots=True)
class FVGZone:
    found: bool
    target_price: float


def detect_falling_wedge(df: pd.DataFrame, lookback: int = 90) -> WedgePattern:
    sample = df.tail(lookback).copy()
    if len(sample) < 30:
        return WedgePattern(False, False, 0.0, 0.0, 999.0)

    x = np.arange(len(sample))
    high_fit = np.polyfit(x, sample["high"].values, deg=1)
    low_fit = np.polyfit(x, sample["low"].values, deg=1)
    upper_now = float(np.polyval(high_fit, len(sample) - 1))
    lower_now = float(np.polyval(low_fit, len(sample) - 1))
    upper_slope = high_fit[0]
    lower_slope = low_fit[0]

    is_falling = upper_slope < 0 and lower_slope < 0
    converging = abs(upper_slope) > abs(lower_slope)
    current_price = float(sample["close"].iloc[-1])
    pre_breakout = current_price <= upper_now * 1.01
    pct_to_upper = ((upper_now - current_price) / current_price) * 100

    valid = bool(is_falling and converging and lower_now < upper_now)
    return WedgePattern(valid, pre_breakout, upper_now, lower_now, pct_to_upper)


def detect_bullish_fvg(df: pd.DataFrame, lower_line_price: float, proximity_pct: float = 3.0) -> FVGZone:
    sample = df.tail(60)
    if len(sample) < 5:
        return FVGZone(False, 0.0)

    for i in range(2, len(sample)):
        c1_high = sample["high"].iloc[i - 2]
        c3_low = sample["low"].iloc[i]
        if c3_low > c1_high:
            fvg_mid = (c3_low + c1_high) / 2
            distance = abs((fvg_mid - lower_line_price) / lower_line_price) * 100 if lower_line_price else 999
            if distance <= proximity_pct:
                return FVGZone(True, float(fvg_mid))
    return FVGZone(False, 0.0)

