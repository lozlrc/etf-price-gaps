"""Loading the quotes that build/quotes extracted."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np

FUNDS = ["SPY", "IVV", "VOO"]
SECOND = 10**9
RECORD = np.dtype([("ts", "<u8"), ("bid", "<u4"), ("ask", "<u4"), ("bid_size", "<u4"), ("ask_size", "<u4"),
                   ("symbol", "u1"), ("kind", "u1"), ("unused", "V6")])


def at(hour: int, minute: int) -> int:
    return (hour * 3600 + minute * 60) * SECOND


@dataclass
class Quotes:
    """One fund's best bid and ask, one row per change. A quote holds until the next row."""

    ts: np.ndarray
    bid: np.ndarray
    ask: np.ndarray
    bid_size: np.ndarray
    ask_size: np.ndarray

    @property
    def mid(self) -> np.ndarray:
        return (self.bid + self.ask) / 2

    def when(self, t: np.ndarray) -> np.ndarray:
        """Row in force at each time t (including a change stamped exactly t)."""
        return np.searchsorted(self.ts, t, side="right") - 1


def load(path: str | Path, start: int = at(9, 35), end: int = at(15, 55)) -> list[Quotes]:
    """Quotes in dollars. Messages sharing a timestamp are one event, so only the
    last state counts, and rows without a normal two-sided market are dropped."""
    d = np.fromfile(path, RECORD)
    out = []
    for k in range(len(FUNDS)):
        q = d[(d["symbol"] == k) & (d["kind"] == 0) & (d["ts"] >= start) & (d["ts"] < end)]
        q = q[np.r_[q["ts"][1:] != q["ts"][:-1], True]]
        q = q[(q["bid"] > 0) & (q["ask"] > q["bid"])]
        out.append(Quotes(q["ts"].astype(np.int64), q["bid"] / 1e4, q["ask"] / 1e4,
                          q["bid_size"].astype(np.int64), q["ask_size"].astype(np.int64)))
    return out
