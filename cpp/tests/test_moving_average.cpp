#include <gtest/gtest.h>

#include "sensorlib/moving_average.hpp"

using sensorlib::MovingAverage;

TEST(MovingAverage, AveragesPartialWindow) {
    MovingAverage filter(4);
    EXPECT_DOUBLE_EQ(filter.update(2.0), 2.0);
    EXPECT_DOUBLE_EQ(filter.update(4.0), 3.0);
}

TEST(MovingAverage, DropsSamplesOutsideWindow) {
    MovingAverage filter(2);
    filter.update(100.0);
    filter.update(2.0);
    EXPECT_DOUBLE_EQ(filter.update(4.0), 3.0);
}
