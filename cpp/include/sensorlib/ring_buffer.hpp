#pragma once

#include <cstddef>
#include <stdexcept>
#include <vector>

namespace sensorlib {

// Fixed-capacity buffer that keeps the most recent values.
// Index 0 is the oldest value, size() - 1 the newest.
template <typename T>
class RingBuffer {
public:
    explicit RingBuffer(std::size_t capacity) : data_(capacity) {
        if (capacity == 0) {
            throw std::invalid_argument("capacity must be positive");
        }
    }

    void push(const T& value) {
        data_[head_] = value;
        head_ = (head_ + 1) % data_.size();
        if (size_ < data_.size()) {
            ++size_;
        }
    }

    const T& operator[](std::size_t index) const {
        const std::size_t oldest = (head_ + data_.size() - size_) % data_.size();
        return data_[(oldest + index) % data_.size()];
    }

    std::size_t size() const { return size_; }
    std::size_t capacity() const { return data_.size(); }

private:
    std::vector<T> data_;
    std::size_t head_ = 0;
    std::size_t size_ = 0;
};

}  // namespace sensorlib
