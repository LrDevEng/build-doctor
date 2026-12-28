#include "sensorlib/moving_average.hpp"

namespace sensorlib {

MovingAverage::MovingAverage(std::size_t window) : samples_(window) {}

double MovingAverage::update(double sample) {
    samples_.push(sample);

    double sum = 0.0;
    for (std::size_t i = 0; i < samples_.size(); ++i) {
        sum += samples_[i];
    }
    return sum / static_cast<double>(samples_.size());
}

}  // namespace sensorlib
