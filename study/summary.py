"""Put the days side by side and apply the rules in PLAN.md.

    uv run python study/summary.py
"""

import json
from pathlib import Path

import numpy as np

EXPLORED = "20190730"


def main() -> None:
    every = {p.stem: json.loads(p.read_text()) for p in sorted(Path("results").glob("2*.json"))}
    days = {d: r for d, r in every.items() if d != EXPLORED}
    print(f"{len(days)} test days; {EXPLORED} was used to build the method and is marked *\n")
    print("the funds            " + "".join(f"{d + ('*' if d == EXPLORED else ''):>11s}" for d in every))
    for name in ("SPY", "IVV", "VOO"):
        for what, form in (("spread_cents", "{:.2f}"), ("shares_waiting", "{:.0f}"), ("shares_traded", "{:,.0f}")):
            print(f"  {name} {what:15s}" + "".join(f"{form.format(r['funds'][name][what]):>11s}" for r in every.values()))

    print("\n1. WHO MOVES FIRST")
    ok = {d: [] for d in days}
    for name in ("SPY", "IVV", "VOO"):
        print(f"  {name} first / chance  " + "".join(f"{r['first_mover']['first'][name]:.2f}/{r['first_mover']['by_chance'][name]:.2f}".rjust(11) for r in every.values()))
    for d, r in days.items():
        f, c = r["first_mover"]["first"], r["first_mover"]["by_chance"]
        ok[d].append(f["SPY"] > max(f["IVV"], f["VOO"]) and f["SPY"] > c["SPY"])
    for other in ("IVV", "VOO"):
        x = [r["lead"][f"SPY over {other}"] for r in every.values()]
        print(f"  {other} still to come, 1 ms " + "".join(f"{v['still_to_come']['1 ms']:11.2f}" for v in x))
        print(f"  {other} still to come, 1 s  " + "".join(f"{v['still_to_come']['1000 ms']:11.2f}" for v in x))
        print(f"  {other} does the correcting " + "".join(f"{v['corrected_by_other']['1 s']:11.2f}" for v in x))
        for d, r in days.items():
            v = r["lead"][f"SPY over {other}"]
            ok[d] += [v["still_to_come"]["1 ms"] > 0.5, v["corrected_by_other"]["1 s"] > 0.5]
    names = ["first in bursts", "IVV later within 1 ms", "IVV corrects", "VOO later within 1 ms", "VOO corrects"]
    passed = [sum(ok[d][i] for d in days) for i in range(5)]
    for n, k in zip(names, passed):
        print(f"    {n:24s} {k} of {len(days)} days")
    print(f"  VERDICT: SPY {'leads' if min(passed) >= 5 else 'has NOT been shown to lead'}")

    print("\n2. HOW LONG GAPS LAST (ms), and share of the day open")
    pairs = list(next(iter(every.values()))["gaps"])
    for p in pairs:
        print(f"  {p:20s}" + "".join(f"{r['gaps'][p]['ms']['p50']:11.1f}" for r in every.values()))
    mid = [r["gaps"][p]["ms"]["p50"] for r in days.values() for p in pairs]
    print(f"  test days: middle length of a pair-day {np.median(mid):.1f} ms, from {min(mid):.1f} to {max(mid):.1f}")
    for q in ("p10", "p25", "p75", "p90"):
        print(f"    {q}: {np.median([r['gaps'][p]['ms'][q] for r in days.values() for p in pairs]):.2f} ms")
    for m in ("60 s", "1800 s"):
        print(f"    with a {m} memory: {np.median([r['gaps'][p]['median_ms_other_memory'][m] for r in days.values() for p in pairs]):.1f} ms")
    print(f"  size when it opens: {np.median([r['gaps'][p]['size_cents'] for r in days.values() for p in pairs]):.2f} cents a share"
          f" ({np.median([r['gaps'][p]['size_bp'] for r in days.values() for p in pairs]):.3f} bp)")
    print(f"  gaps a day, all pairs: " + "".join(f"{sum(r['gaps'][p]['n'] for p in pairs):11,d}" for r in every.values()))
    print(f"  share of the day open: " + "".join(f"{100 * sum(r['gaps'][p]['share_of_day'] for p in pairs):10.1f}%" for r in every.values()))

    print("\n3. DO THEY PAY")
    for d in ("none", "20 us", "1 ms", "100 ms"):
        t = [r["gaps"][p]["trades"][d] for r in days.values() for p in pairs]
        n = sum(x["n"] for x in t)
        print(f"  delay {d:7s} {n:6,d} trades  before fees {sum(x['gross_bp'] * x['n'] for x in t) / n:+.2f} bp"
              f"  after fees {sum(x['net_bp'] * x['n'] for x in t) / n:+.2f} bp  won {sum(x['won'] * x['n'] for x in t) / n:.2%}  ${sum(x['dollars'] for x in t):,.0f}")
    best = {p: sum(r["gaps"][p]["trades"]["20 us"]["net_bp"] > 0 for r in days.values()) for p in pairs}
    print(f"  pair-days ahead after fees at 20 us: {sum(best.values())} of {len(days) * len(pairs)}")
    print(f"  VERDICT: {'it pays' if max(best.values()) >= 5 else 'it does not pay'}")
    print("  kindest case, $ a day: " + "".join(f"{sum(r['gaps'][p]['kindest']['dollars'] for p in pairs):11,.0f}" for r in every.values()))
    print("  gaps worth the fee:    " + "".join(f"{np.average([r['gaps'][p]['kindest']['good'] for p in pairs], weights=[r['gaps'][p]['n'] for p in pairs]):10.1%} " for r in every.values()))


if __name__ == "__main__":
    main()
