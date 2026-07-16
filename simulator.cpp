#include <iostream>
#include <vector>
#include <chrono>
#include <cstdint>
#include <array>
#include <algorithm>

enum class Side { BUY, SELL };

struct Order {
    uint64_t id;
    uint32_t price;
    uint32_t quantity;
    Side side;
    uint32_t next; // for linked list in order book
};

const uint32_t MAX_PRICE = 100000;
const uint32_t NULL_INDEX = 0xFFFFFFFF;

class ObjectPool {
public:
    ObjectPool(size_t capacity) : pool(capacity), free_head(0) {
        for (size_t i = 0; i < capacity - 1; ++i) {
            pool[i].next = i + 1;
        }
        pool[capacity - 1].next = NULL_INDEX;
    }

    uint32_t allocate() {
        if (free_head == NULL_INDEX) return NULL_INDEX;
        uint32_t index = free_head;
        free_head = pool[index].next;
        return index;
    }

    void free(uint32_t index) {
        pool[index].next = free_head;
        free_head = index;
    }

    Order& get(uint32_t index) {
        return pool[index];
    }

private:
    std::vector<Order> pool;
    uint32_t free_head;
};

struct PriceLevel {
    uint32_t head = NULL_INDEX;
    uint32_t tail = NULL_INDEX;
};

class MatchingEngine {
public:
    MatchingEngine(size_t max_orders) : pool(max_orders) {
        // Initialize best_ask and best_bid to safe limits
        best_ask = MAX_PRICE;
        best_bid = 0;
    }

    void process_order(uint64_t id, uint32_t price, uint32_t quantity, Side side) {
        if (price >= MAX_PRICE || price == 0) return; // Prevent out-of-bounds access

        if (side == Side::BUY) {
            while (quantity > 0 && best_ask <= price && best_ask < MAX_PRICE) {
                PriceLevel& level = asks[best_ask];
                while (level.head != NULL_INDEX && quantity > 0) {
                    uint32_t order_idx = level.head;
                    Order& matched_order = pool.get(order_idx);

                    uint32_t trade_qty = std::min(quantity, matched_order.quantity);
                    quantity -= trade_qty;
                    matched_order.quantity -= trade_qty;

                    if (matched_order.quantity == 0) {
                        level.head = matched_order.next;
                        pool.free(order_idx);
                    }
                }
                if (level.head == NULL_INDEX) {
                    level.tail = NULL_INDEX;
                    // Fast forward to next best ask
                    do {
                        best_ask++;
                    } while (best_ask < MAX_PRICE && asks[best_ask].head == NULL_INDEX);
                }
            }
            if (quantity > 0) {
                add_to_book(id, price, quantity, Side::BUY);
            }
        } else { // SELL
            while (quantity > 0 && best_bid >= price && best_bid > 0) {
                PriceLevel& level = bids[best_bid];
                while (level.head != NULL_INDEX && quantity > 0) {
                    uint32_t order_idx = level.head;
                    Order& matched_order = pool.get(order_idx);

                    uint32_t trade_qty = std::min(quantity, matched_order.quantity);
                    quantity -= trade_qty;
                    matched_order.quantity -= trade_qty;

                    if (matched_order.quantity == 0) {
                        level.head = matched_order.next;
                        pool.free(order_idx);
                    }
                }
                if (level.head == NULL_INDEX) {
                    level.tail = NULL_INDEX;
                    // Fast forward to next best bid
                    do {
                        best_bid--;
                    } while (best_bid > 0 && bids[best_bid].head == NULL_INDEX);
                }
            }
            if (quantity > 0) {
                add_to_book(id, price, quantity, Side::SELL);
            }
        }
    }

private:
    void add_to_book(uint64_t id, uint32_t price, uint32_t quantity, Side side) {
        uint32_t index = pool.allocate();
        if (index == NULL_INDEX) return; // out of memory

        Order& order = pool.get(index);
        order.id = id;
        order.price = price;
        order.quantity = quantity;
        order.side = side;
        order.next = NULL_INDEX;

        if (side == Side::BUY) {
            PriceLevel& level = bids[price];
            if (level.tail != NULL_INDEX) {
                pool.get(level.tail).next = index;
            } else {
                level.head = index;
            }
            level.tail = index;
            if (price > best_bid) {
                best_bid = price;
            }
        } else {
            PriceLevel& level = asks[price];
            if (level.tail != NULL_INDEX) {
                pool.get(level.tail).next = index;
            } else {
                level.head = index;
            }
            level.tail = index;
            if (price < best_ask) {
                best_ask = price;
            }
        }
    }

    ObjectPool pool;
    // Flat arrays indexed by price limit
    std::array<PriceLevel, MAX_PRICE> bids{};
    std::array<PriceLevel, MAX_PRICE> asks{};
    uint32_t best_bid;
    uint32_t best_ask;
};

void run_benchmark() {
    const int NUM_ORDERS = 10000000;
    MatchingEngine engine(NUM_ORDERS + 1);

    std::vector<Order> test_orders;
    test_orders.reserve(NUM_ORDERS);

    // Deterministic order generation for stable benchmarking
    for (int i = 0; i < NUM_ORDERS; ++i) {
        uint32_t price = 50000 + (i % 1000) - 500;
        uint32_t qty = 100;
        Side side = (i % 2 == 0) ? Side::BUY : Side::SELL;
        if (side == Side::BUY) {
            price -= 10;
        } else {
            price += 10;
        }

        // Induce crosses to measure matching loop speed
        if (i % 10 == 0) {
            side = (i % 2 == 0) ? Side::BUY : Side::SELL;
            if (side == Side::BUY) {
                price += 500;
            } else {
                price -= 500;
            }
        }

        test_orders.push_back({(uint64_t)i, price, qty, side, 0});
    }

    auto start = std::chrono::high_resolution_clock::now();

    for (const auto& order : test_orders) {
        engine.process_order(order.id, order.price, order.quantity, order.side);
    }

    auto end = std::chrono::high_resolution_clock::now();
    auto duration = std::chrono::duration_cast<std::chrono::microseconds>(end - start);

    double ops_per_sec = (double)NUM_ORDERS / (duration.count() / 1e6);
    std::cout << "Processed " << NUM_ORDERS << " orders in " << duration.count() << " us.\n";
    std::cout << "Throughput: " << ops_per_sec << " orders/sec\n";
    std::cout << "Average Latency: " << (double)duration.count() / NUM_ORDERS << " us/order\n";
}

int main() {
    std::cout << "Starting benchmark..." << std::endl;
    run_benchmark();
    return 0;
}
