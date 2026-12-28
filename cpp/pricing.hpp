#pragma once
#include <cmath>

namespace late_alarm {

inline double norm_cdf(double x) { return 0.5 * std::erfc(-x / std::sqrt(2.0)); }

}  // namespace late_alarm
