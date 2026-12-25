"""Questions 2 and 3: how long do price gaps last, and do they pay?

A share of SPY and a share of VOO are different slices of the same basket, so their
prices differ by a ratio. Within a day that ratio barely moves. fair_ratio tracks it
from past quotes only, and a gap is when one fund's BID is above the other's ASK
once the ratio is applied: you could sell one and buy the other for more than you
pay, before fees.
"""

import numpy as np

from tape import SECOND, Quotes

FEE = 0.0030  # dollars a share to take liquidity, the cap US rules allowed on these days


def merged(a: Quotes, b: Quotes) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Every time either fund's quote changes, and the row of each in force then."""
    t = np.union1d(a.ts, b.ts)
    t = t[t >= max(a.ts[0], b.ts[0])]
    return t, a.when(t), b.when(t)


def fair_ratio(t: np.ndarray, log_ratio: np.ndarray, memory_s: float = 300) -> np.ndarray:
    """Average of the log price ratio over the recent past, weighted by how long each
    value lasted and forgetting with the given memory. The value at t[i] uses
    nothing after t[i], and not even the quote that arrived at t[i]."""
    dt = np.diff(t) / SECOND
    fair = np.empty(len(t))
    fair[0] = log_ratio[0]
    top = bottom = 0.0
    keep = np.exp(-dt / memory_s)
    add = 1 - keep
    for i in range(1, len(t)):
        top = top * keep[i - 1] + log_ratio[i - 1] * add[i - 1]
        bottom = bottom * keep[i - 1] + add[i - 1]
        fair[i] = top / bottom if bottom > 0 else log_ratio[0]
    return fair


def episodes(open_: np.ndarray, t: np.ndarray, warm_ns: int = 60 * SECOND) -> tuple[np.ndarray, np.ndarray]:
    """Row where each run of True starts, and the row where it ends (first False)."""
    x = open_ & (t >= t[0] + warm_ns)
    edge = np.diff(np.r_[False, x, False].astype(np.int8))
    start, end = np.flatnonzero(edge == 1), np.flatnonzero(edge == -1)
    whole = end < len(t)  # one still open at the end of the day has no known length
    return start[whole], end[whole]


def gaps(a: Quotes, b: Quotes, least_bp: float = 0.0, memory_s: float = 300) -> dict:
    """Runs where selling a and buying b is ahead by more than least_bp, before fees."""
    t, ia, ib = merged(a, b)
    fair = fair_ratio(t, np.log(a.mid[ia]) - np.log(b.mid[ib]), memory_s)
    edge = (np.log(a.bid[ia]) - np.log(b.ask[ib]) - fair) * 1e4
    start, end = episodes(edge > least_bp, t)
    return dict(t=t, ia=ia, ib=ib, fair=fair, edge=edge, start=start, end=end, lasted=t[end] - t[start])


def trade(a: Quotes, b: Quotes, g: dict, delay_ns: int, patience_s: float = 600) -> dict:
    """Sell a and buy b at every gap, `delay_ns` after it opens, at whatever is quoted
    by then; close both, equally late, once the midpoints agree again or patience runs
    out. One position at a time, sized to what is displayed, four taker fees.

    Orders go out as soon as the gap is seen, so a gap that vanished during the delay
    is still traded. That is what being slow costs.
    """
    t, fair = g["t"], g["fair"]
    middle = np.log(a.mid[g["ia"]]) - np.log(b.mid[g["ib"]]) - fair
    level = np.flatnonzero(middle <= 0)
    busy, rows = -1, []
    for s in g["start"]:
        if t[s] <= busy:
            continue
        t_in = t[s] + delay_ns
        k = np.searchsorted(level, s, side="right")
        t_see = min(t[level[k]] if k < len(level) else t[-1], t[s] + int(patience_s * SECOND))
        t_out = max(t_see, t_in) + delay_ns
        if t_out > t[-1]:
            break
        i, j = a.when(t_in), b.when(t_in)
        m, n = a.when(t_out), b.when(t_out)
        shares = np.exp(fair[s])  # shares of b worth one share of a
        size = min(a.bid_size[i], b.ask_size[j] / shares)
        gross = (a.bid[i] - a.ask[m]) + shares * (b.bid[n] - b.ask[j])
        rows.append((gross, 2 * FEE * (1 + shares), size, a.bid[i], t_out - t[s]))
        busy = t_out
    r = np.array(rows).reshape(-1, 5)
    per = 1e4 / r[:, 3] if len(r) else np.zeros(0)
    return dict(trades=len(r), gross_bp=r[:, 0] * per, net_bp=(r[:, 0] - r[:, 1]) * per,
                dollars=float(((r[:, 0] - r[:, 1]) * r[:, 2]).sum()), size=r[:, 2], held_ns=r[:, 4])
