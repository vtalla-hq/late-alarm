#include <pybind11/pybind11.h>

#include "pricing.hpp"

PYBIND11_MODULE(_core, m) { m.def("norm_cdf", &late_alarm::norm_cdf); }
