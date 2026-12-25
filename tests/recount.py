"""Count the gaps again with separate, deliberately simple code, and compare.

    uv run python tests/recount.py 20191030 0 1 60 40     day, sell, buy, start minute, minutes
"""

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent / "study"))
from gaps import gaps  # noqa: E402
from tape import RECORD, SECOND, at, load  # noqa: E402


def simple(day: str, a: int, b: int, lo: int, hi: int) -> list[int]:
    """One record at a time, sharing nothing with study/ but the file layout."""
    d = np.fromfile(f"build/{day}.bin", RECORD)
    d = d[(d["kind"] == 0) & ((d["symbol"] == a) | (d["symbol"] == b)) & (d["ts"] >= at(9, 35)) & (d["ts"] < hi)]
    rows = list(zip(d["ts"].tolist(), d["symbol"].tolist(), d["bid"].tolist(), d["ask"].tolist()))
    book, out = {}, []
    top = bottom = ratio = 0.0
    before = first = opened = None
    for n, (t, s, bid, ask) in enumerate(rows):
        if 0 < bid < ask:
            book[s] = (bid, ask)
        if (n + 1 < len(rows) and rows[n + 1][0] == t) or len(book) < 2:
            continue
        first = t if first is None else first
        if before is not None:
            keep = math.exp(-(t - before) / SECOND / 300)
            top, bottom = top * keep + ratio * (1 - keep), bottom * keep + 1 - keep
        (abid, aask), (bbid, bask) = book[a], book[b]
        ratio, before = math.log((abid + aask) / 2) - math.log((bbid + bask) / 2), t
        fair = top / bottom if bottom > 0 else ratio
        is_open = math.log(abid) - math.log(bask) > fair and t >= first + 60 * SECOND
        if is_open and opened is None:
            opened = t
        if not is_open and opened is not None:
            if opened >= lo:
                out.append(t - opened)
            opened = None
    return sorted(out)


if __name__ == "__main__":
    day, a, b, start, minutes = sys.argv[1], *map(int, sys.argv[2:6])
    lo = at(9, 35) + start * 60 * SECOND
    hi = lo + minutes * 60 * SECOND
    q = load(f"build/{day}.bin", end=hi)
    g = gaps(q[a], q[b])
    study = sorted(g["lasted"][g["t"][g["start"]] >= lo].tolist())
    again = simple(day, a, b, lo, hi)
    assert study == again and study, (len(study), len(again))
    print(f"{day}: {len(study)} gaps, every length identical")
