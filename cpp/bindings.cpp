#include <pybind11/numpy.h>
#include <pybind11/pybind11.h>

#include "pricing.hpp"

namespace py = pybind11;
namespace la = late_alarm;
using Array = py::array_t<double, py::array::c_style | py::array::forcecast>;
using namespace py::literals;

namespace {

la::Yields yields(const Array& par) {
  la::require(par.ndim() == 1 && par.shape(0) == la::kYields, "par must hold 8 yields");
  la::Yields out;
  std::copy_n(par.data(), la::kYields, out.begin());
  return out;
}

template <class Values>
Array array(const Values& values) { return Array(py::ssize_t(values.size()), values.data()); }

template <auto Pnl>
Array pnl(const Array& par, double vol, int days, const Array& moves, int threads) {
  la::require(moves.ndim() == 2 && moves.shape(1) == la::kFactors, "moves must have 10 columns");
  const la::Yields y = yields(par);
  std::vector<double> out;
  {
    py::gil_scoped_release release;
    out = Pnl(y, vol, days, moves.data(), std::size_t(moves.shape(0)), threads);
  }
  return array(out);
}

}  // namespace

PYBIND11_MODULE(_core, m) {
  m.def("zero_curve", [](const Array& par) {
    auto c = la::zero_curve(yields(par));
    return py::make_tuple(array(c.times), array(c.discounts));
  }, "par"_a);
  m.def("bond", [](const Array& par, double coupon, double maturity, double age) {
    auto b = la::bond(yields(par), coupon, maturity, age);
    return py::dict("price"_a = b.price, "duration"_a = b.duration, "convexity"_a = b.convexity, "dv01"_a = b.dv01);
  }, "par"_a, "coupon"_a, "maturity"_a, "age"_a);
  m.def("option", [](bool is_call, double spot, double strike, double time, double rate, double vol) {
    auto o = la::option(is_call, spot, strike, time, rate, vol);
    return py::dict("price"_a = o.price, "delta"_a = o.delta, "gamma"_a = o.gamma, "vega"_a = o.vega,
                    "theta"_a = o.theta, "rho"_a = o.rho);
  }, "is_call"_a, "spot"_a, "strike"_a, "time"_a, "rate"_a, "vol"_a);
  m.def("implied_vol", &la::implied_vol, "is_call"_a, "price"_a, "spot"_a, "strike"_a, "time"_a, "rate"_a);
  m.def("sensitivities", [](const Array& par, double vol) {
    auto s = la::sensitivities(yields(par), vol);
    return py::make_tuple(array(s.first), array(s.second));
  }, "par"_a, "vol"_a);
  m.def("pnl_full", &pnl<la::pnl_full>, "par"_a, "vol"_a, "days"_a, "moves"_a, "threads"_a = la::kMaxThreads);
  m.def("pnl_shortcut", &pnl<la::pnl_shortcut>, "par"_a, "vol"_a, "days"_a, "moves"_a, "threads"_a = la::kMaxThreads);
}
