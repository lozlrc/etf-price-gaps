"""Every measurement, on made-up prices where the right answer is known.

    uv run python tests/test_method.py
"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent / "study"))
from gaps import FEE, fair_ratio, gaps, trade  # noqa: E402
from lead import cross_correlation, first_mover, lead_summary, who_corrects  # noqa: E402
from tape import SECOND, Quotes, at  # noqa: E402

MS = 10**6
OPEN = at(9, 35)


def quotes(ts, mid, spread=0.01, size=500) -> Quotes:
    """Round a wanted midpoint to whole-cent quotes and keep only the changes."""
    bid = np.round(np.round((mid - spread / 2) * 100) / 100, 2)
    keep = np.r_[True, bid[1:] != bid[:-1]]
    ts, bid = np.asarray(ts, np.int64)[keep], bid[keep]
    n = np.full(len(ts), size)
    return Quotes(ts, bid, np.round(bid + spread, 2), n, n)


def market(delays_ms, scale=(300.0, 302.0, 276.0), flicker=(0, 0, 0), seed=0, moves=20000):
    """One hidden index that jumps at random times. Fund k shows each jump after its
    own delay, and may also flicker by a cent for no reason and come straight back."""
    rng = np.random.default_rng(seed)
    t = OPEN + np.cumsum(rng.exponential(0.2 * SECOND, moves)).astype(np.int64)
    index = np.exp(np.cumsum(rng.normal(0, 1e-4, moves)))
    out = []
    for d, s, f in zip(delays_ms, scale, flicker):
        ts, mid = t + int(d * MS) + rng.integers(0, 1000, moves), s * index
        if f:
            when = np.sort(rng.integers(t[0], t[-1], f))
            base = mid[np.searchsorted(ts, when, side="right") - 1]
            ts = np.concatenate([ts, when, when + 50 * MS])
            mid = np.concatenate([mid, base + 0.01, base])
            order = np.argsort(ts, kind="stable")
            ts, mid = ts[order], mid[order]
        out.append(quotes(ts, mid))
    return out


def test_lead():
    a, b, c = market((0, 5, 20))
    r = lead_summary(a, b)
    assert 4 * MS <= r["peak_lag_ns"] <= 6.5 * MS and r["to_come"] > 0.95, r
    r = lead_summary(a, c)
    assert 16 * MS <= r["peak_lag_ns"] <= 25 * MS, r
    back = lead_summary(b, a)
    assert -6.5 * MS <= back["peak_lag_ns"] <= -4 * MS and back["to_come"] < 0.05, back
    lags, x = cross_correlation(a, b)
    _, y = cross_correlation(b, a)
    assert np.allclose(x, y[::-1], atol=0.02)  # swapping the funds mirrors the curve
    same = market((0, 0, 0), seed=3)
    r = lead_summary(same[0], same[1])
    # with no leader the curve is flat around zero, so where exactly it peaks means nothing
    assert abs(r["peak_lag_ns"]) < 0.1 * MS and r["peak"] - r["at_zero"] < 0.005 and 0.45 < r["to_come"] < 0.55, r
    print("who leads: finds 5 and 20 ms delays, and no leader when there is none")


def test_who_corrects():
    a, _, c = market((0, 0, 400), moves=30000)
    r, back = who_corrects(a, c), who_corrects(c, a)
    assert r["share_b"] > 0.9 and back["share_b"] < 0.1 and r["closed"] > 0.6, (r, back)
    same = market((0, 0, 0), flicker=(20000, 20000, 0), seed=3, moves=30000)
    r = who_corrects(same[0], same[1])
    assert 0.4 < r["share_b"] < 0.6, r  # both flicker, both fix their own flickers
    print("who corrects: the late fund, and a draw when both are equally noisy")


def test_first_mover():
    r = first_mover(market((0, 0.3, 0.6)))
    assert r["first"][0] > 0.95 and 0.25 * MS < r["median_delay_ns"][1] < 0.35 * MS, r
    # fund 3 flickers constantly but always follows: it must not be mistaken for the leader
    noisy = market((0, 0.3, 0.6), flicker=(0, 0, 40000), seed=5)
    r = first_mover(noisy)
    assert r["first"][0] > r["first"][2] and r["by_chance"][2] >= r["by_chance"][0] - 0.05, r
    follows = lead_summary(noisy[0], noisy[2])
    assert follows["peak_lag_ns"] > 0 and follows["to_come"] > 0.9, follows
    print("first mover: right fund, and constant flicker doesn't win it")


def test_fair_ratio():
    t = OPEN + np.arange(2000) * SECOND
    x = np.full(2000, 0.1)
    assert np.allclose(fair_ratio(t, x), 0.1)
    rng = np.random.default_rng(1)
    x = 0.1 + rng.normal(0, 1e-4, 2000)
    y = x.copy()
    y[1200:] += 1.0
    assert np.array_equal(fair_ratio(t, x)[:1201], fair_ratio(t, y)[:1201])  # the future never leaks back
    assert np.abs(fair_ratio(t, x)[600:] - 0.1).max() < 3e-5
    print("fair ratio: steady, and blind to the future")


def pair(gap_ms: float, jump: float = 0.15):
    """Two funds in step for ten minutes; then a jumps and b follows gap_ms later."""
    beat = OPEN + np.arange(0, 1200) * SECOND // 2
    n = len(beat)
    hit = beat[-1] + SECOND
    end = hit + 100 * SECOND
    a = Quotes(np.r_[beat, hit, end], np.r_[np.full(n, 300.00), 300.00 + jump, 300.00 + jump],
               np.r_[np.full(n, 300.01), 300.01 + jump, 300.01 + jump], np.full(n + 2, 400), np.full(n + 2, 400))
    follow = hit + int(gap_ms * MS)
    b = Quotes(np.r_[beat, follow, end], np.r_[np.full(n, 150.00), 150.00 + jump / 2, 150.00 + jump / 2],
               np.r_[np.full(n, 150.01), 150.01 + jump / 2, 150.01 + jump / 2], np.full(n + 2, 600), np.full(n + 2, 600))
    return a, b


def test_gaps():
    for ms in (0.05, 7, 2500):
        a, b = pair(ms)
        g = gaps(a, b)
        assert len(g["start"]) == 1 and g["lasted"][0] == int(ms * MS), g["lasted"]
        # a is 15 cents too high; a bid against b ask gives up half a spread on each side
        want = 1e4 * (np.log(300.15 / 150.01) - np.log(300.005 / 150.005))
        assert abs(g["edge"][g["start"][0]] - want) < 0.01
        assert len(gaps(b, a)["start"]) == 0  # nothing to do the other way round
    print("gaps: exact lengths from 50 us to 2.5 s, right size, right direction")


def test_trade():
    a, b = pair(7)
    g = gaps(a, b)
    fast = trade(a, b, g, delay_ns=1000)
    # sell a at 300.15, buy two b at 150.01; b catches up; buy a back at 300.16, sell b at 150.075
    gross = (300.15 - 300.16) + 2 * (150.075 - 150.01)
    assert fast["trades"] == 1 and abs(fast["gross_bp"][0] - gross / 300.15 * 1e4) < 0.02, fast
    assert abs(fast["net_bp"][0] - (gross - 2 * FEE * 3) / 300.15 * 1e4) < 0.02
    assert abs(fast["size"][0] - 300) < 0.1 and abs(fast["dollars"] - 300 * (gross - 2 * FEE * 3)) < 0.1
    late = trade(a, b, g, delay_ns=20 * MS)  # b has already moved: pay every spread for nothing
    assert late["trades"] == 1 and abs(late["gross_bp"][0] + (0.01 + 2 * 0.01) / 300.15 * 1e4) < 0.02, late
    print("trading: hand-worked profit when fast, hand-worked loss when late")


if __name__ == "__main__":
    test_lead()
    test_who_corrects()
    test_first_mover()
    test_fair_ratio()
    test_gaps()
    test_trade()
    print("ALL METHOD TESTS PASSED")
