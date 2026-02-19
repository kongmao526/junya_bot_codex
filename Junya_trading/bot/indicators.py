from __future__ import annotations

from typing import Dict

import numpy as np
import pandas as pd


def _ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False).mean()


def _rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    up = delta.clip(lower=0)
    down = -delta.clip(upper=0)
    gain = up.ewm(alpha=1 / period, adjust=False).mean()
    loss = down.ewm(alpha=1 / period, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def _adx(df: pd.DataFrame, period: int = 14) -> tuple[pd.Series, pd.Series, pd.Series]:
    high = df["high"]
    low = df["low"]
    close = df["close"]

    plus_dm = high.diff()
    minus_dm = -low.diff()
    plus_dm = plus_dm.where((plus_dm > minus_dm) & (plus_dm > 0), 0.0)
    minus_dm = minus_dm.where((minus_dm > plus_dm) & (minus_dm > 0), 0.0)

    tr1 = high - low
    tr2 = (high - close.shift()).abs()
    tr3 = (low - close.shift()).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.rolling(window=period, min_periods=period).mean()

    plus_di = 100 * (plus_dm.rolling(window=period, min_periods=period).mean() / atr)
    minus_di = 100 * (minus_dm.rolling(window=period, min_periods=period).mean() / atr)

    dx = ((plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)) * 100
    adx = dx.rolling(window=period, min_periods=period).mean()
    return adx, plus_di, minus_di


def _atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high = df["high"]
    low = df["low"]
    close = df["close"]
    tr = pd.concat(
        [(high - low), (high - close.shift()).abs(), (low - close.shift()).abs()], axis=1
    ).max(axis=1)
    return tr.rolling(window=period, min_periods=period).mean()


def _macd(close: pd.Series) -> tuple[pd.Series, pd.Series, pd.Series]:
    ema12 = _ema(close, 12)
    ema26 = _ema(close, 26)
    macd = ema12 - ema26
    signal = macd.ewm(span=9, adjust=False).mean()
    hist = macd - signal
    return macd, signal, hist


def compute_indicators(df: pd.DataFrame) -> Dict:
    if df.empty or len(df) < 60:
        raise ValueError("OHLCV data is insufficient for indicators")

    close = df["close"]
    df = df.copy()

    df["ema9"] = _ema(close, 9)
    df["ema20"] = _ema(close, 20)
    df["ema55"] = _ema(close, 55)

    adx, adx_pos, adx_neg = _adx(df, 14)
    df["adx"] = adx
    df["adx_pos"] = adx_pos
    df["adx_neg"] = adx_neg
    df["rsi"] = _rsi(close, 14)

    mid = close.rolling(20).mean()
    std = close.rolling(20).std()
    df["bb_upper"] = mid + 2 * std
    df["bb_lower"] = mid - 2 * std
    df["pct_b"] = (close - df["bb_lower"]) / (df["bb_upper"] - df["bb_lower"]).replace(
        0, np.nan
    )

    df["atr"] = _atr(df, 14)
    macd, macd_signal, macd_hist = _macd(close)
    df["macd"] = macd
    df["macd_signal"] = macd_signal
    df["macd_hist"] = macd_hist

    last = df.iloc[-1]

    if last["ema9"] > last["ema20"] > last["ema55"] and last["adx"] >= 20:
        trend = "BULL"
    elif last["ema9"] < last["ema20"] < last["ema55"] and last["adx"] >= 20:
        trend = "BEAR"
    else:
        trend = "RANGE"

    return {
        "price": float(last["close"]),
        "ema9": float(last["ema9"]),
        "ema20": float(last["ema20"]),
        "ema55": float(last["ema55"]),
        "adx": float(last["adx"]),
        "adx_pos": float(last["adx_pos"]),
        "adx_neg": float(last["adx_neg"]),
        "rsi": float(last["rsi"]),
        "bb_upper": float(last["bb_upper"]),
        "bb_lower": float(last["bb_lower"]),
        "pct_b": float(last["pct_b"]),
        "atr": float(last["atr"]),
        "macd": float(last["macd"]),
        "macd_signal": float(last["macd_signal"]),
        "macd_hist": float(last["macd_hist"]),
        "trend": trend,
    }
