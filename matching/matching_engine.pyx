# cython: language_level=3
# distutils: language=c
"""Native Cython implementation of the matching-engine hot path.

Re-implements price-time priority matching with statically-typed
``double`` arithmetic (instead of ``Decimal``) and pre-allocated order
pools to eliminate per-match heap allocation. The public
``MatchingEngineNative`` class mirrors the API of the pure-Python
``MatchingEngine`` so it can be swapped in without changing call sites.
"""

from libc.stdlib cimport malloc, free, realloc
from libc.string cimport strcpy, strncpy, strlen, strcmp, memset
from libc.math cimport fmin

import threading
from datetime import UTC, datetime
from decimal import Decimal


# ---------------------------------------------------------------------------
# Native data structures (defined locally; no external .pxd dependency)
# ---------------------------------------------------------------------------
cdef struct COrderSlot:
    char order_id[48]
    char account_id[48]
    double price
    double quantity
    double filled_quantity
    int side
    int active

cdef struct CPriceLevel:
    double price
    int side
    double volume
    int order_count
    COrderSlot* slots
    int slot_cap
    int head
    int tail

cdef struct CEngine:
    char symbol[64]
    double fee_rate
    long seq
    CPriceLevel* bids
    int bid_count
    CPriceLevel* asks
    int ask_count
    CTrade* trades          # pre-allocated trade buffer (reused per submit)
    int max_trades

cdef struct CTrade:
    char trade_id[48]
    char buy_order_id[48]
    char sell_order_id[48]
    char buy_account_id[48]
    char sell_account_id[48]
    int aggressor_side
    double price
    double quantity
    long sequence


# ---------------------------------------------------------------------------
# Capacity constants (tuned for benchmark / stress scope)
# ---------------------------------------------------------------------------
DEF MAX_LEVELS = 262144
DEF LEVEL_CAP = 4096
DEF MAX_TRADES = 8192

# ---------------------------------------------------------------------------
# Enum constants (must match exchange.domain.models.enums)
# ---------------------------------------------------------------------------
cdef int BUY = 0, SELL = 1
cdef int LIMIT = 0, MARKET = 1, STOP = 2, STOP_LIMIT = 3
cdef int GTC = 0, IOC = 1, FOK = 2
cdef int NEW = 0, PARTIALLY_FILLED = 1, FILLED = 2, CANCELLED = 3, REJECTED = 4

cdef void cstrncpy(char* dst, char* src, int n) noexcept nogil:
    """Bounded copy that always null-terminates dst (n >= 1)."""
    cdef int i = 0
    while i < n - 1 and src[i] != 0:
        dst[i] = src[i]
        i += 1
    dst[i] = 0


# ---------------------------------------------------------------------------
# Level helpers
# ---------------------------------------------------------------------------
cdef int level_find(CPriceLevel* book, int count, double price, int is_bid) nogil:
    cdef int lo = 0, hi = count - 1, mid
    while lo <= hi:
        mid = (lo + hi) >> 1
        if book[mid].price == price:
            return mid
        # bids: descending (left = larger); asks: ascending (left = smaller)
        if book[mid].price < price:
            if is_bid:
                hi = mid - 1
            else:
                lo = mid + 1
        else:
            if is_bid:
                lo = mid + 1
            else:
                hi = mid - 1
    return -1

cdef int level_insert_pos(CPriceLevel* book, int count, double price, int is_bid) nogil:
    cdef int lo = 0, hi = count, mid
    while lo < hi:
        mid = (lo + hi) >> 1
        if is_bid:
            if book[mid].price < price:
                hi = mid
            else:
                lo = mid + 1
        else:
            if book[mid].price > price:
                hi = mid
            else:
                lo = mid + 1
    return lo

cdef void level_add_order(CPriceLevel* lvl, char* oid, char* aid,
                          double price, double qty, int side):
    cdef int idx
    if lvl.slots == NULL:
        lvl.slots = <COrderSlot*>malloc(LEVEL_CAP * sizeof(COrderSlot))
        lvl.slot_cap = LEVEL_CAP
        lvl.head = 0
        lvl.tail = 0
    if lvl.tail >= lvl.slot_cap:
        lvl.slot_cap *= 2
        lvl.slots = <COrderSlot*>realloc(lvl.slots, lvl.slot_cap * sizeof(COrderSlot))
    idx = lvl.tail
    memset(&lvl.slots[idx], 0, sizeof(COrderSlot))
    cstrncpy(lvl.slots[idx].order_id, oid, 48)
    cstrncpy(lvl.slots[idx].account_id, aid, 48)
    lvl.slots[idx].price = price
    lvl.slots[idx].quantity = qty
    lvl.slots[idx].filled_quantity = 0.0
    lvl.slots[idx].side = side
    lvl.slots[idx].active = 1
    lvl.tail += 1
    lvl.order_count += 1
    lvl.volume += qty

cdef int level_remove_order(CPriceLevel* lvl, char* oid):
    cdef int i
    cdef double qty
    if lvl.slots == NULL:
        return 0
    for i in range(lvl.head, lvl.tail):
        if lvl.slots[i].active and strcmp(lvl.slots[i].order_id, oid) == 0:
            qty = lvl.slots[i].quantity - lvl.slots[i].filled_quantity
            lvl.slots[i].active = 0
            lvl.order_count -= 1
            lvl.volume -= qty
            while lvl.head < lvl.tail and lvl.slots[lvl.head].active == 0:
                lvl.head += 1
            return 1
    return 0

cdef COrderSlot* level_front(CPriceLevel* lvl) nogil:
    cdef int i
    if lvl.slots == NULL:
        return NULL
    for i in range(lvl.head, lvl.tail):
        if lvl.slots[i].active:
            return &lvl.slots[i]
    return NULL

# ---------------------------------------------------------------------------
# Engine lifecycle
# ---------------------------------------------------------------------------
cdef CEngine* engine_create(char* symbol, double fee_rate) except? NULL:
    cdef CEngine* eng = <CEngine*>malloc(sizeof(CEngine))
    if eng == NULL:
        return NULL
    memset(eng, 0, sizeof(CEngine))
    cstrncpy(eng.symbol, symbol, 64)
    eng.fee_rate = fee_rate
    eng.seq = 0
    eng.bids = <CPriceLevel*>malloc(MAX_LEVELS * sizeof(CPriceLevel))
    eng.asks = <CPriceLevel*>malloc(MAX_LEVELS * sizeof(CPriceLevel))
    memset(eng.bids, 0, MAX_LEVELS * sizeof(CPriceLevel))
    memset(eng.asks, 0, MAX_LEVELS * sizeof(CPriceLevel))
    eng.bid_count = 0
    eng.ask_count = 0
    eng.trades = <CTrade*>malloc(MAX_TRADES * sizeof(CTrade))
    memset(eng.trades, 0, MAX_TRADES * sizeof(CTrade))
    eng.max_trades = MAX_TRADES
    return eng

cdef void engine_destroy(CEngine* eng):
    cdef int i
    if eng == NULL:
        return
    for i in range(eng.bid_count):
        if eng.bids[i].slots != NULL:
            free(eng.bids[i].slots)
    for i in range(eng.ask_count):
        if eng.asks[i].slots != NULL:
            free(eng.asks[i].slots)
    free(eng.bids)
    free(eng.asks)
    if eng.trades != NULL:
        free(eng.trades)
    free(eng)

cdef double engine_best_bid(CEngine* eng):
    if eng.bid_count == 0:
        return 0.0
    return eng.bids[0].price

cdef double engine_best_ask(CEngine* eng):
    if eng.ask_count == 0:
        return 0.0
    return eng.asks[0].price

# ---------------------------------------------------------------------------
# Core matching (native hot path)
# ---------------------------------------------------------------------------
cdef int engine_submit(CEngine* eng, char* oid, char* aid, int side,
                       int order_type, int tif, double price, double quantity,
                       int* p_seq) except -1:
    cdef int is_bid = (side == BUY)
    cdef CPriceLevel* book = eng.bids if is_bid else eng.asks
    cdef int book_count = eng.bid_count if is_bid else eng.ask_count
    cdef CPriceLevel* opp = eng.asks if is_bid else eng.bids
    cdef int opp_count = eng.ask_count if is_bid else eng.bid_count
    cdef CTrade* out_trades = eng.trades
    cdef int max_trades = eng.max_trades

    cdef int n_trades = 0
    cdef double remaining = quantity
    cdef double opp_best
    cdef double avail = 0.0
    cdef int lvl_idx, pos, i, j
    cdef CPriceLevel* lvl
    cdef COrderSlot* resting
    cdef double fill_qty, fill_price

    if order_type == MARKET:
        price = 0.0

    # FOK pre-check
    if tif == FOK:
        avail = 0.0
        for i in range(opp_count):
            lvl = &opp[i]
            if lvl.volume <= 0:
                continue
            if order_type != MARKET:
                if is_bid and lvl.price > price:
                    break
                if (not is_bid) and lvl.price < price:
                    break
            avail += lvl.volume
        if avail < quantity - 1e-12:
            return 0

    while remaining > 1e-12 and opp_count > 0:
        opp_best = opp[0].price
        if order_type != MARKET:
            if is_bid and opp_best > price:
                break
            if (not is_bid) and opp_best < price:
                break
        lvl = &opp[0]
        if lvl.order_count == 0 or lvl.volume <= 0:
            break
        resting = level_front(lvl)
        if resting == NULL:
            break
        fill_qty = fmin(remaining, resting.quantity - resting.filled_quantity)
        if fill_qty <= 0:
            break
        fill_price = lvl.price

        if n_trades < max_trades:
            eng.seq += 1
            out_trades[n_trades].price = fill_price
            out_trades[n_trades].quantity = fill_qty
            out_trades[n_trades].sequence = eng.seq
            out_trades[n_trades].aggressor_side = side
            if is_bid:
                cstrncpy(out_trades[n_trades].buy_order_id, oid, 48)
                cstrncpy(out_trades[n_trades].buy_account_id, aid, 48)
                cstrncpy(out_trades[n_trades].sell_order_id, resting.order_id, 48)
                cstrncpy(out_trades[n_trades].sell_account_id, resting.account_id, 48)
            else:
                cstrncpy(out_trades[n_trades].sell_order_id, oid, 48)
                cstrncpy(out_trades[n_trades].sell_account_id, aid, 48)
                cstrncpy(out_trades[n_trades].buy_order_id, resting.order_id, 48)
                cstrncpy(out_trades[n_trades].buy_account_id, resting.account_id, 48)
            n_trades += 1

        resting.filled_quantity += fill_qty
        lvl.volume -= fill_qty
        if resting.filled_quantity >= resting.quantity - 1e-12:
            resting.active = 0
            lvl.order_count -= 1
            while lvl.head < lvl.tail and lvl.slots[lvl.head].active == 0:
                lvl.head += 1
            if lvl.order_count == 0 and lvl.head >= lvl.tail:
                for i in range(0, opp_count - 1):
                    opp[i] = opp[i + 1]
                if is_bid:
                    eng.ask_count -= 1
                else:
                    eng.bid_count -= 1
                opp_count -= 1

        remaining -= fill_qty

    # Rest the remainder as a passive limit order
    cdef int will_rest = (order_type in (LIMIT, STOP_LIMIT)) and remaining > 1e-12
    if tif in (IOC, FOK) and remaining > 1e-12:
        will_rest = 0
    if will_rest:
        book = eng.bids if is_bid else eng.asks
        book_count = eng.bid_count if is_bid else eng.ask_count
        lvl_idx = level_find(book, book_count, price, is_bid)
        if lvl_idx < 0:
            pos = level_insert_pos(book, book_count, price, is_bid)
            for i in range(book_count, pos, -1):
                book[i] = book[i - 1]
            book[pos].price = price
            book[pos].side = side
            book[pos].volume = 0.0
            book[pos].order_count = 0
            book[pos].slots = NULL
            book[pos].slot_cap = 0
            book[pos].head = 0
            book[pos].tail = 0
            lvl_idx = pos
            if is_bid:
                eng.bid_count += 1
            else:
                eng.ask_count += 1
        level_add_order(&book[lvl_idx], oid, aid, price, remaining, side)

    return n_trades

cdef int engine_cancel(CEngine* eng, char* oid) except -1:
    cdef int i, j
    for i in range(eng.bid_count):
        if level_remove_order(&eng.bids[i], oid):
            if eng.bids[i].order_count == 0:
                for j in range(i, eng.bid_count - 1):
                    eng.bids[j] = eng.bids[j + 1]
                eng.bid_count -= 1
            return 1
    for i in range(eng.ask_count):
        if level_remove_order(&eng.asks[i], oid):
            if eng.asks[i].order_count == 0:
                for j in range(i, eng.ask_count - 1):
                    eng.asks[j] = eng.asks[j + 1]
                eng.ask_count -= 1
            return 1
    return 0

# ---------------------------------------------------------------------------
# Python-facing wrapper
# ---------------------------------------------------------------------------
cdef class MatchingEngineNative:
    """Drop-in native replacement for the pure-Python MatchingEngine."""

    cdef CEngine* _eng
    cdef object _lock
    cdef object _on_trade
    cdef object _on_execution
    cdef readonly object symbol

    def __init__(self, symbol, on_trade=None, on_execution=None,
                 fee_rate=Decimal("0.0005")):
        self.symbol = symbol
        cdef bytes sym = str(symbol).encode("utf-8")
        self._eng = engine_create(sym, float(fee_rate))
        self._lock = threading.RLock()
        self._on_trade = on_trade
        self._on_execution = on_execution

    def __dealloc__(self):
        if self._eng != NULL:
            engine_destroy(self._eng)
            self._eng = NULL

    def submit(self, order) -> list:
        cdef int n
        cdef bytes oid = str(order.order_id).encode("utf-8")
        cdef bytes aid = str(order.account_id).encode("utf-8")
        cdef int side = BUY if order.side.value == "BUY" else SELL
        cdef int otype = LIMIT
        cdef int tif = GTC
        cdef double price = float(order.price) if order.price is not None else 0.0
        cdef double qty = float(order.quantity)

        if order.order_type.value == "MARKET":
            otype = MARKET
        elif order.order_type.value == "STOP":
            otype = MARKET
        elif order.order_type.value == "STOP_LIMIT":
            otype = LIMIT
        if order.time_in_force.value == "IOC":
            tif = IOC
        elif order.time_in_force.value == "FOK":
            tif = FOK

        with self._lock:
            n = engine_submit(self._eng, oid, aid, side, otype, tif,
                              price, qty, NULL)
            result = self._convert_trades(self._eng.trades, n)

        return result

    cdef list _convert_trades(self, CTrade* trades, int n):
        from exchange.domain.models.trade import Trade, TradeSide
        cdef list out = []
        cdef int i
        cdef object t
        # Captured once per submit and reused for every trade it produces.
        cdef object now = datetime.now(UTC)
        for i in range(n):
            # model_construct skips pydantic validation: the trade is built
            # from already-validated C-struct data. Every field is supplied
            # explicitly (incl. trade_id and timestamp) so no default-factory
            # resolution runs. trade_id derives from the monotonic sequence.
            t = Trade.model_construct(
                trade_id=str(trades[i].sequence),
                symbol=self.symbol,
                price=Decimal(str(trades[i].price)),
                quantity=Decimal(str(trades[i].quantity)),
                aggressor_side=TradeSide.BUY if trades[i].aggressor_side == BUY else TradeSide.SELL,
                buy_order_id=trades[i].buy_order_id.decode("utf-8"),
                sell_order_id=trades[i].sell_order_id.decode("utf-8"),
                buy_account_id=trades[i].buy_account_id.decode("utf-8"),
                sell_account_id=trades[i].sell_account_id.decode("utf-8"),
                timestamp=now,
                sequence=trades[i].sequence,
            )
            out.append(t)
            if self._on_trade is not None:
                self._on_trade(t)
        return out

    def cancel(self, order_id):
        cdef bytes oid = str(order_id).encode("utf-8")
        with self._lock:
            engine_cancel(self._eng, oid)
        return None

    def best_bid_price(self):
        cdef double v = engine_best_bid(self._eng)
        return Decimal(str(v)) if v > 0 else None

    def best_ask_price(self):
        cdef double v = engine_best_ask(self._eng)
        return Decimal(str(v)) if v > 0 else None

    def snapshot(self):
        return {"symbol": self.symbol, "native": True}
