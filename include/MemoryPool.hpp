#pragma once

#include <vector>
#include <cstdint>
#include <cassert>
#include <memory>
#include <type_traits>
#include <cstdlib>

namespace trading {

template <typename T, size_t BlockSize = 1024 * 1024>
class MemoryPool {
    static_assert(std::is_trivially_destructible_v<T>, "T must be trivially destructible for this simple pool.");

public:
    MemoryPool() {
        allocate_block();
    }

    ~MemoryPool() {
        for (auto* block : blocks_) {
            std::free(block);
        }
    }

    // No copy or move semantics to prevent accidental overhead.
    MemoryPool(const MemoryPool&) = delete;
    MemoryPool& operator=(const MemoryPool&) = delete;
    MemoryPool(MemoryPool&&) = delete;
    MemoryPool& operator=(MemoryPool&&) = delete;

    [[nodiscard]] T* allocate() noexcept {
        if (free_list_ != nullptr) {
            T* ptr = free_list_;
            // The first few bytes of the free object are used to store the pointer to the next free object
            free_list_ = *reinterpret_cast<T**>(ptr);
            return ptr;
        }

        if (current_index_ >= BlockSize) {
            allocate_block();
        }

        return &current_block_[current_index_++];
    }

    void deallocate(T* ptr) noexcept {
        assert(ptr != nullptr);
        // Link the freed pointer to the head of the free list
        *reinterpret_cast<T**>(ptr) = free_list_;
        free_list_ = ptr;
    }

private:
    void allocate_block() {
        // Allocate raw memory aligned to alignof(T)
        // posix_memalign could be used, but std::malloc is sufficient if T's alignment is fundamental.
        // C++17 std::aligned_alloc is better.
        void* ptr = std::aligned_alloc(alignof(T), sizeof(T) * BlockSize);
        if (!ptr) {
            throw std::bad_alloc();
        }

        current_block_ = static_cast<T*>(ptr);
        blocks_.push_back(current_block_);
        current_index_ = 0;
    }

    std::vector<T*> blocks_;
    T* current_block_{nullptr};
    size_t current_index_{0};
    T* free_list_{nullptr};
};

} // namespace trading
