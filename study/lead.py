"""Question 1: when the index moves, which fund moves first?

Several ways, which can disagree if one of them is fooled:

cross_correlation   Hayashi and Yoshida's estimator for prices that change at
                    irregular times, with one series slid along the other
                    (Hoffmann, Rosenbaum and Yoshida 2013). No resampling to a
                    grid, which would hide anything faster than the grid.
still_to_come       When a moves, how much of b's matching move hasn't happened yet?
                    1 means a always leads, 0 that it always follows, 1/2 a draw.
who_corrects        When two funds disagree, which one moves to end it? The one that
                    does is following. This is the idea behind "component shares" in
                    the price discovery literature (Gonzalo and Granger 1995).
first_mover         For each burst in which all three funds step the same way, who
                    stepped first and how long the others took.
"""

import numpy as np

from tape import SECOND, Quotes

LAGS_NS = np.unique(np.round(np.concatenate([[0], np.geomspace(1e3, 1e9, 61)])).astype(np.int64))


def changes(q: Quotes) -> tuple[np.ndarray, np.ndarray]:
    """Times and log prices at which the midpoint actually changes."""
    p = np.log(q.mid)
    keep = np.r_[True, p[1:] != p[:-1]]
    return q.ts[keep], p[keep]


def cross_correlation(a: Quotes, b: Quotes, lags: np.ndarray = LAGS_NS) -> tuple[np.ndarray, np.ndarray]:
    """Correlation of a's moves with b's moves `lag` later, for lags either side of
    zero. A peak at a positive lag means a leads. Moves last a while, so the curve is
    broad: a peak that is barely higher than the value at zero is not a lead."""
    ta, pa = changes(a)
    tb, pb = changes(b)
    ra, rb = np.diff(pa), np.diff(pb)
    norm = np.sqrt((ra**2).sum() * (rb**2).sum())
    both = np.concatenate([-lags[:0:-1], lags])
    out = np.empty(len(both))
    for i, lag in enumerate(both):
        # b's intervals that overlap (start, end], once b is moved `lag` earlier
        first = np.searchsorted(tb, ta[:-1] + lag, side="right") - 1
        last = np.searchsorted(tb, ta[1:] + lag, side="left")
        first, last = np.clip(first, 0, len(tb) - 1), np.clip(last, 0, len(tb) - 1)
        out[i] = (ra * (pb[last] - pb[first])).sum() / norm
    return both, out


def still_to_come(a: Quotes, b: Quotes, window_ns: int = 100_000_000) -> float:
    """b's average move in the direction of each move in a, from `window_ns` before to
    `window_ns` after it: the share that comes at or after a's move. A flicker in a
    that b ignores adds nothing to either side, so it can't create a leader."""
    ta, pa = changes(a)
    tb, pb = changes(b)
    t, way = ta[1:], np.sign(np.diff(pa))

    def value(rows: np.ndarray) -> np.ndarray:
        return pb[np.clip(rows, 0, len(pb) - 1)]

    just_before = value(np.searchsorted(tb, t, side="left") - 1)
    earlier = value(np.searchsorted(tb, t - window_ns, side="right") - 1)
    later = value(np.searchsorted(tb, t + window_ns, side="right") - 1)
    before, after = (way * (just_before - earlier)).sum(), (way * (later - just_before)).sum()
    return float(after / (before + after))


def who_corrects(a: Quotes, b: Quotes, horizon_ns: int = SECOND, every_ns: int = SECOND // 10) -> dict:
    """Share of the correcting done by b, from regressing each fund's next move on how
    far apart the two are now. 1 means b always comes to a, so a leads."""
    from gaps import fair_ratio, merged

    t, ia, ib = merged(a, b)
    pa, pb = np.log(a.mid[ia]), np.log(b.mid[ib])
    apart = pa - pb - fair_ratio(t, pa - pb)
    grid = np.arange(t[0] + 60 * SECOND, t[-1] - horizon_ns, every_ns)
    now, then = np.searchsorted(t, grid, side="right") - 1, np.searchsorted(t, grid + horizon_ns, side="right") - 1
    z = apart[now] - apart[now].mean()
    by_a = -(z * (pa[then] - pa[now])).sum() / (z**2).sum()  # a falls when it is too high
    by_b = (z * (pb[then] - pb[now])).sum() / (z**2).sum()  # b rises when a is too high
    return dict(share_b=float(by_b / (by_a + by_b)), closed=float(by_a + by_b))


def lead_summary(a: Quotes, b: Quotes) -> dict:
    lags, c = cross_correlation(a, b)
    k = int(np.argmax(c))
    return dict(peak_lag_ns=int(lags[k]), peak=float(c[k]), at_zero=float(c[lags == 0][0]), to_come=still_to_come(a, b))


def first_mover(quotes: list[Quotes], quiet_ns: int = 1_000_000) -> dict:
    """Bursts are runs of midpoint changes, across all funds, with no pause longer
    than `quiet_ns`. Only bursts where every fund ends up moving the same way count.

    A fund whose price flickers more is first more often by luck, so `by_chance` is
    the same tally after shuffling who made each change within its burst.
    """
    ts, who, step = [], [], []
    for k, q in enumerate(quotes):
        t, p = changes(q)
        ts.append(t[1:])
        who.append(np.full(len(t) - 1, k))
        step.append(np.diff(p))
    ts, who, step = map(np.concatenate, (ts, who, step))
    order = np.argsort(ts, kind="stable")
    ts, who, step = ts[order], who[order], step[order]
    burst = np.cumsum(np.r_[0, np.diff(ts) > quiet_ns])
    n, funds = burst[-1] + 1, len(quotes)
    net = np.zeros((n, funds))
    np.add.at(net, (burst, who), step)
    start = np.full((n, funds), np.iinfo(np.int64).max)
    np.minimum.at(start, (burst, who), ts)
    together = (net > 0).all(1) | (net < 0).all(1)
    s = start[together]
    order2 = np.sort(s, 1)
    clear = order2[:, 0] < order2[:, 1]  # a tie has no first mover
    winner = np.argmin(s, 1)
    firsts = np.bincount(winner[clear], minlength=funds)
    rng = np.random.default_rng(0)
    luck = np.zeros(funds)
    inside = together[burst]
    b, w = burst[inside], who[inside]
    head = np.r_[True, b[1:] != b[:-1]]
    for _ in range(50):
        mixed = w[np.lexsort((rng.random(len(b)), b))]
        luck += np.bincount(mixed[head], minlength=funds)
    delay = [np.median((s[clear] - order2[clear, :1])[winner[clear] != k, k]) if (winner[clear] != k).any() else np.nan
             for k in range(funds)]
    return dict(bursts=int(together.sum()), ties=int((~clear).sum()), first=firsts / max(1, firsts.sum()),
                by_chance=luck / luck.sum(), median_delay_ns=np.array(delay))
