"""All three questions for one day. Nothing here is chosen by looking at the day.

    uv run python study/run.py build/20190730.bin     writes results/20190730.json
"""

import itertools
import json
import sys
from pathlib import Path

import numpy as np

from gaps import FEE, gaps, trade
from lead import changes, first_mover, still_to_come, who_corrects
from tape import FUNDS, RECORD, SECOND, load

DELAYS_NS = {"none": 0, "20 us": 20_000, "1 ms": 1_000_000, "100 ms": 100_000_000}


def main() -> None:
    path = Path(sys.argv[1])
    q = load(path)
    raw = np.fromfile(path, RECORD)
    out: dict = {"funds": {}, "lead": {}, "gaps": {}}
    for k, name in enumerate(FUNDS):
        x, lasted = q[k], np.diff(q[k].ts)
        traded = raw[(raw["symbol"] == k) & np.isin(raw["kind"], (1, 2))]
        out["funds"][name] = dict(
            price=float(x.mid.mean()), spread_cents=float(100 * ((x.ask - x.bid)[:-1] * lasted).sum() / lasted.sum()),
            shares_waiting=float(np.median(x.bid_size)), shares_traded=int(traded["bid_size"].sum()), price_changes=len(changes(x)[0]))
    f = first_mover(q)
    out["first_mover"] = dict(bursts=f["bursts"], first=dict(zip(FUNDS, f["first"].tolist())),
                              by_chance=dict(zip(FUNDS, f["by_chance"].tolist())), median_delay_us=dict(zip(FUNDS, (f["median_delay_ns"] / 1e3).tolist())))
    for i, j in itertools.combinations(range(3), 2):
        out["lead"][f"{FUNDS[i]} over {FUNDS[j]}"] = dict(
            still_to_come={f"{w} ms": still_to_come(q[i], q[j], int(w * 1e6)) for w in (0.1, 1, 10, 100, 1000)},
            corrected_by_other={f"{h} s": who_corrects(q[i], q[j], int(h * SECOND))["share_b"] for h in (0.1, 1, 10)})
    for i, j in itertools.permutations(range(3), 2):
        a, b = q[i], q[j]
        g = gaps(a, b)
        s, ms = g["start"], g["lasted"] / 1e6
        price, size_b = a.bid[g["ia"][s]], np.exp(g["fair"][s])
        fee_in = FEE * (1 + size_b) / price * 1e4  # one side of the trade only
        ahead = g["edge"][s] - fee_in
        size = np.minimum(a.bid_size[g["ia"][s]], b.ask_size[g["ib"][s]] / size_b)
        trades = {}
        for label, d in DELAYS_NS.items():
            r = trade(a, b, g, d)
            trades[label] = dict(n=r["trades"], gross_bp=float(r["gross_bp"].mean()), net_bp=float(r["net_bp"].mean()),
                                 won=float((r["net_bp"] > 0).mean()), dollars=r["dollars"])
        out["gaps"][f"sell {FUNDS[i]}, buy {FUNDS[j]}"] = dict(
            n=len(ms), ms={f"p{p}": float(np.percentile(ms, p)) for p in (10, 25, 50, 75, 90)},
            share_of_day=float(g["lasted"].sum() / (g["t"][-1] - g["t"][0])),
            size_bp=float(np.median(g["edge"][s])), size_cents=float(np.median(g["edge"][s] * price / 100)),
            median_ms_other_memory={f"{m} s": float(np.median(gaps(a, b, memory_s=m)["lasted"]) / 1e6) for m in (60, 1800)},
            trades=trades,
            # the kindest case: catch every gap at once, take only the good ones, and get out for free
            kindest=dict(good=float((ahead > 0).mean()), dollars=float((ahead / 1e4 * price * size)[ahead > 0].sum())))
    Path("results").mkdir(exist_ok=True)
    (Path("results") / f"{path.stem}.json").write_text(json.dumps(out, indent=1) + "\n")
    print(path.stem, "done")


if __name__ == "__main__":
    main()
