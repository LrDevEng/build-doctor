#include <gtest/gtest.h>

#include "sensorlib/ring_buffer.hpp"

using sensorlib::RingBuffer;

TEST(RingBuffer, StartsEmpty) {
    RingBuffer<int> buffer(3);
    EXPECT_EQ(buffer.size(), 0u);
    EXPECT_EQ(buffer.capacity(), 3u);
}

TEST(RingBuffer, KeepsInsertionOrder) {
    RingBuffer<int> buffer(3);
    buffer.push(1);
    buffer.push(2);
    EXPECT_EQ(buffer[0], 1);
    EXPECT_EQ(buffer[1], 2);
}

TEST(RingBuffer, OverwritesOldestWhenFull) {
    RingBuffer<int> buffer(3);
    for (int value = 1; value <= 5; ++value) {
        buffer.push(value);
    }
    EXPECT_EQ(buffer.size(), 3u);
    EXPECT_EQ(buffer[0], 3);
    EXPECT_EQ(buffer[2], 5);
}

TEST(RingBuffer, RejectsZeroCapacity) {
    EXPECT_THROW(RingBuffer<int>(0), std::invalid_argument);
}
