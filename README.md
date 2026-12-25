# etf-price-gaps

SPY, IVV and VOO hold the same 500 stocks. This asks three questions about them,
using every order message on seven Nasdaq days:

1. When the index moves, which fund moves first?
2. When their prices drift apart, how long does the gap last?
3. Could anyone profit from the gaps, after the spread and fees?

**Status: the method is written and tested on made-up prices. No real answer has been
looked at yet.** Guesses are written down first, in [GUESSES.md](GUESSES.md).

```
make && uv run python tests/test_method.py
gunzip -c data/07302019.NASDAQ_ITCH50.gz | build/quotes build/20190730.bin SPY IVV VOO
```
