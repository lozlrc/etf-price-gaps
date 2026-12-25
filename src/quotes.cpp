// quotes -- pull the best bid and ask of a few symbols out of a full Nasdaq day.
//
//   gunzip -c data/07302019.NASDAQ_ITCH50.gz | build/quotes build/20190730.bin SPY IVV VOO
//
// Reads the day once from standard input, so it never has to be unpacked to disk.
// Writes a 32-byte record each time a symbol's best bid or ask changes in price or
// size, and one for each trade against a displayed order.
#include <cinttypes>
#include <cstdio>
#include <string>
#include <vector>

#include "engine.hpp"

namespace {
#pragma pack(push, 1)
struct Record {
    uint64_t ts;           // nanoseconds since midnight, stamped by the exchange
    uint32_t bid, ask;     // 1/10000 dollar, 0 if that side is empty; for a trade, bid = its price
    uint32_t bid_size, ask_size;  // for a trade, bid_size = shares
    uint8_t symbol, kind;  // kind 0 quote, 1 trade with a buyer crossing, 2 with a seller, 3 halt, 4 resume
    uint8_t unused[6];
};
#pragma pack(pop)
static_assert(sizeof(Record) == 32);

struct Tape {
    std::vector<std::string> want;
    std::vector<int16_t> index = std::vector<int16_t>(1 << 16, kUnknown);  // by stock locate
    std::vector<lob::Top> last;
    std::vector<uint64_t> quotes;
    const lob::Feed<Tape>* feed = nullptr;
    FILE* out = nullptr;
    uint64_t now = 0;
    static constexpr int16_t kUnknown = -2, kNo = -1;

    int find(uint16_t locate) {
        int16_t& i = index[locate];
        if (i == kUnknown) {
            i = kNo;
            for (size_t k = 0; k < want.size(); ++k)
                if (feed->sym_of(locate) == want[k]) i = int16_t(k);
        }
        return i;
    }
    void write(const Record& r) { std::fwrite(&r, sizeof r, 1, out); }
    static uint32_t cap(uint64_t q) { return q > 0xFFFFFFFFull ? 0xFFFFFFFFu : uint32_t(q); }

    void on_resting(const lob::Market&, const lob::Resting& e) {
        const int i = find(e.locate);
        if (i < 0 || !e.executed) return;
        write({e.ts, e.price, 0, e.shares, 0, uint8_t(i), uint8_t(e.side == 1 ? 1 : 2), {}});
    }
    void on_book_event(const lob::Market& m, uint16_t locate, uint64_t ts) {
        const int i = find(locate);
        if (i < 0) return;
        now = ts;
        const lob::Top t = m.top(locate);
        lob::Top& p = last[size_t(i)];
        if (t.bid_px == p.bid_px && t.ask_px == p.ask_px && t.bid_qty == p.bid_qty && t.ask_qty == p.ask_qty) return;
        p = t;
        ++quotes[size_t(i)];
        write({ts, t.bid_px, t.ask_px, cap(t.bid_qty), cap(t.ask_qty), uint8_t(i), 0, {}});
    }
    void on_trading_state(uint16_t locate, bool trading) {
        const int i = find(locate);
        if (i >= 0) write({now, 0, 0, 0, 0, uint8_t(i), uint8_t(trading ? 4 : 3), {}});
    }
};
}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) { std::fprintf(stderr, "usage: gunzip -c DAY.gz | %s <out.bin> <symbol>...\n", argv[0]); return 2; }
    Tape tape;
    for (int i = 2; i < argc; ++i) tape.want.push_back(argv[i]);
    tape.last.resize(tape.want.size());
    tape.quotes.resize(tape.want.size());
    tape.out = std::fopen(argv[1], "wb");
    if (!tape.out) { std::perror(argv[1]); return 1; }
    lob::Feed<Tape> feed(tape);
    tape.feed = &feed;
    const auto r = lob::run_file("/dev/stdin", feed, ~0ull, 0);
    if (std::fclose(tape.out) != 0 || r.msgs == 0) { std::fprintf(stderr, "nothing read or could not write\n"); return 1; }
    std::printf("%s: %" PRIu64 " messages%s, anomalies %" PRIu64 ", still open %zu\n", argv[1], r.msgs,
                r.truncated ? " (CUT SHORT)" : "", feed.anomalies(), feed.mkt.live_orders());
    for (size_t i = 0; i < tape.want.size(); ++i)
        if (tape.quotes[i] == 0) { std::fprintf(stderr, "no quotes for %s\n", tape.want[i].c_str()); return 1; }
    return 0;
}
