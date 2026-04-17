"""Scanner-specific exceptions for clean handling and logging."""


class NoBarsForTicker(Exception):
    """No OHLCV available from Polygon or yfinance for this symbol/timeframe."""
