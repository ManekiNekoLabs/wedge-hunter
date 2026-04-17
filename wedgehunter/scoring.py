from __future__ import annotations

from wedgehunter.indicators import IndicatorSignals
from wedgehunter.patterns import FVGZone, WedgePattern


def calculate_score(
    wedge: WedgePattern,
    fvg: FVGZone,
    signals: IndicatorSignals,
    optional_filters: dict[str, bool],
) -> int:
    score = 0
    if wedge.is_valid:
        score += 30
    if wedge.pre_breakout:
        score += 15
    if fvg.found:
        score += 15
    if signals.rsi_curl_up:
        score += 12
    if signals.rsi_divergence_bullish:
        score += 10
    if signals.ut_bot_bullish:
        score += 8
    if signals.volume_contracting:
        score += 10

    if optional_filters.get("macd_bullish") and signals.macd_bullish:
        score += 4
    if optional_filters.get("stoch_crossover_lt30") and signals.stoch_bullish_under_30:
        score += 3
    if optional_filters.get("adx_below_25") and signals.adx_below_25:
        score += 3
    return min(100, max(0, score))

