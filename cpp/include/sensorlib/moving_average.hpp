#pragma once

#include <cstddef>

#include "sensorlib/ring_buffer.hpp"

namespace sensorlib {

// Smooths a noisy signal by averaging the last `window` samples.
class MovingAverage {
public:
    explicit MovingAverage(std::size_t window);

    // Adds a sample and returns the average of the samples seen so far,
    // limited to the last `window`.
    double update(double sample);

private:
    RingBuffer<double> samples_;
};

}  // namespace sensorlib
