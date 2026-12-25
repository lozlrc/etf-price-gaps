# etf-price-gaps

SPY, IVV and VOO hold the same 500 stocks, so their prices should move together. This
study asks three questions, using every Nasdaq order message on seven trading days.

| question | answer on six test days |
|---|---|
| Which fund moves first? | SPY usually, but it missed the bar set in advance |
| How long does a price gap last? | About 1.4 ms in the middle case; one in ten lasts over 0.25 s |
| Could you profit by trading the gaps? | No. After costs, 0 of 36 fund-pair days made money |

The method was built on July 30, 2019. The rules in [PLAN.md](PLAN.md) were committed
before the other six days were run, once each. Full numbers: [results/summary.txt](results/summary.txt).

## 1. SPY usually moves first, but this doesn't prove it leads

The plan asked for five of six days on every check.

| check | days passed |
|---|---|
| SPY is first most often when all three move together | 5 of 6 |
| VOO still has most of its move to make 1 ms around SPY's | 5 of 6 |
| IVV still has most of its move to make 1 ms around SPY's | **4 of 6** |
| VOO does most of the correcting when it and SPY disagree | 6 of 6 |
| IVV does most of the correcting when it and SPY disagree | 6 of 6 |

One IVV miss was close (0.495 against a bar of 0.5). It still counts as a miss.

There is another reason for care. Funds with wider spreads also did more of the
correcting (correlation 0.78 over 14 fund-days, checked after the results were in). A
wide spread makes a midpoint jumpy, and a jumpy price corrects itself more, so some of
what looks like following may only be noise.

## 2. Gaps are short and very small

A gap means you could sell one fund at its bid and buy another at its ask for more than
their usual price ratio, before fees. The six test days had 35,354 of them.

- A quarter closed within 0.15 ms, and a quarter lasted more than 24 ms.
- The typical gap was worth 0.22 cents a share when it opened.
- The usual ratio is a five-minute average of the past. With one minute the middle
  length is 0.9 ms, and with thirty minutes it is 1.8 ms.

## 3. Costs are far bigger than the gaps

| order arrives | per trade before fees | after fees |
|---|---|---|
| at once | -0.50 bp | -0.88 bp |
| 20 microseconds later | -0.52 bp | -0.90 bp |
| 1 ms later | -0.81 bp | -1.19 bp |
| 100 ms later | -1.19 bp | -1.58 bp |

One bp is 0.01%, about 3 cents on a $300 share. Being faster helps but doesn't fix it:
trades lose even with no delay and no fees, because getting out means crossing both
spreads again. The four fees add about 1.2 cents a share to a gap worth 0.22 cents.

The kindest case catches every gap instantly, takes only those worth more than the fee,
and gets out for free. It makes $706 in total over six days, across all pairs.

This only tests a trader who crosses the spread. It doesn't test a market maker, who
earns the spread and could use the other funds to set better quotes.

## What this can't tell you

- **It sees one exchange.** These funds trade on many, so some gaps here may not have
  existed at the best price across the whole market.
- **Seven days is few**, and they are the days Nasdaq published, not a random sample.
- **Fees and delays are assumptions**: $0.0030 a share, and the same delay for both orders.

## Checks

- Each measurement is tested on made-up prices where the right answer is known.
- A second, simpler program recounts the gaps in three samples. All 404 lengths match.
- The order books come from [itch-lob](https://github.com/lozlrc/itch-lob), which read
  2.2 billion messages here with no anomalies.

## Run it

Needs a C++20 compiler, [uv](https://docs.astral.sh/uv/), and Nasdaq's public sample
TotalView-ITCH 5.0 files in `data/`. Days are read compressed.

```
git submodule update --init
make
uv run python tests/test_method.py
gunzip -c data/07302019.NASDAQ_ITCH50.gz | build/quotes build/20190730.bin SPY IVV VOO
uv run python study/run.py build/20190730.bin
uv run python study/summary.py        # needs all seven days
```
