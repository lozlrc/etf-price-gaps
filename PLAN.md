# Plan

Written on 2026-12-25 after looking at one day, July 30, 2019, and before looking at
any other. The other six days are run once with this code: August 30, October 18,
October 30 and December 30, 2019, January 30, 2020, and August 13, 2021.

No guesses were written down before looking at July 30.

## What July 30 changed

- The cross-correlation peak was flat on top, so it says nothing here. Dropped.
- Over windows of 100 ms and more, VOO's midpoint seems to lead SPY's. Weighting each
  price by the shares waiting reverses that, so long windows of plain midpoints are
  reported but decide nothing.
- Added: when two funds disagree, which one moves to end it?

## 1. Which fund moves first?

"SPY leads" needs all three, on at least five of the six days, against both others:

- in bursts where all three move the same way, SPY is first more often than either
  other fund, and more often than shuffling the burst would give;
- when SPY's midpoint changes, more than half of the other fund's matching move within
  1 ms is still to come;
- when the two disagree, the other fund does more than half of the correcting over the
  next second.

## 2. How long does a gap last?

A gap is when you could sell one fund at its bid and buy the other at its ask for more
than their usual price ratio, before fees. Reported: the middle length, the spread of
lengths, and how much of the day a gap is open. The usual ratio is a five-minute
average of the past; one minute and thirty minutes are reported beside it.

## 3. Do gaps pay?

Trade every gap: sell the dear one, buy the cheap one, close when the midpoints agree
again. Taker fees of $0.0030 a share, four times. Orders arrive 0, 20 microseconds,
1 ms or 100 ms after the gap opens.

"It pays" needs a positive average after fees at 20 microseconds, for the same pair of
funds, on at least five of the six days.

Also reported, as a ceiling and not a strategy: catch every gap instantly, take only
those worth more than the fee, and close for free.
