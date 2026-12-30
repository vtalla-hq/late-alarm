// Any input must give finite numbers or std::invalid_argument.
// With clang: libFuzzer (-fsanitize=fuzzer). With GCC: -DSELF_CHECK adds a main() that checks a few known answers,
// runs the threads and feeds random bytes to the same function.
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>

#include "pricing.hpp"

namespace la = late_alarm;

namespace {

void check(bool ok, const char* what) {
  if (ok) return;
  std::fprintf(stderr, "failed: %s\n", what);
  std::abort();
}

struct Bytes {
  const std::uint8_t* data;
  std::size_t left;
  template <class T>
  T take() {
    T out{};
    const std::size_t n = std::min(left, sizeof(T));
    if (n > 0) std::memcpy(&out, data, n);
    data += n;
    left -= n;
    return out;
  }
  // One number in 16 is any double at all, the rest are of the size the function expects
  double number(double scale) {
    return take<std::uint8_t>() % 16 == 0 ? take<double>() : scale * take<std::int16_t>() / 32768.0;
  }
};

template <class Values>
void check_finite(const Values& values, const char* what) {
  for (double x : values) check(std::isfinite(x), what);
}

template <class F>
void allow_refusal(F f) {
  try {
    f();
  } catch (const std::invalid_argument&) {
  }
}

}  // namespace

extern "C" int LLVMFuzzerTestOneInput(const std::uint8_t* data, std::size_t size) {
  Bytes in{data, size};
  const bool is_call = in.take<std::uint8_t>() % 2;
  const int days = in.take<std::int8_t>() % 40;
  la::Yields par;
  for (double& y : par) y = in.number(0.2);
  const double vol = in.number(1), a = in.number(200), b = in.number(200), c = in.number(2), d = in.number(0.2);
  const double maturity = 0.5 * (in.take<std::uint8_t>() % 24);
  std::vector<double> moves(3 * la::kFactors);
  for (double& x : moves) x = in.number(0.3);

  allow_refusal([&] { check_finite(la::zero_curve(par).discounts, "zero_curve"); });
  allow_refusal([&] {
    auto o = la::bond(par, d, maturity, c);
    check_finite(std::array{o.price, o.duration, o.convexity, o.dv01}, "bond");
  });
  allow_refusal([&] {
    auto o = la::option(is_call, a, b, c, d, vol);
    check_finite(std::array{o.price, o.delta, o.gamma, o.vega, o.theta, o.rho}, "option");
  });
  allow_refusal([&] {
    const double price = 0.1 * a, implied = la::implied_vol(is_call, price, a, b, c, d);
    check(std::isfinite(implied), "implied_vol");
    const double back = la::option_price(is_call, a, b, c, d, implied);
    check(std::abs(back - price) <= 1e-9 * (a + b * std::exp(-d * c)), "implied_vol doesn't give the price back");
  });
  allow_refusal([&] {
    auto s = la::sensitivities(par, vol);
    check_finite(s.first, "first");
    check_finite(s.second, "second");
  });
  const bool usable = std::all_of(moves.begin(), moves.end(), [](double x) { return std::isfinite(x); });
  allow_refusal([&] {
    check_finite(la::pnl_full(par, vol, days, moves.data(), 3, 1), "pnl_full");
    check(usable, "pnl_full took a move that isn't finite");
  });
  allow_refusal([&] {
    check_finite(la::pnl_shortcut(par, vol, days, moves.data(), 3, 1), "pnl_shortcut");
    check(usable, "pnl_shortcut took a move that isn't finite");
  });
  return 0;
}

#ifdef SELF_CHECK
int main() {
  // Same published values as tests/test_core.py
  check(std::abs(la::option(true, 42, 40, 0.5, 0.1, 0.2).price - 4.759422) < 1e-6, "call price");
  la::Yields flat;
  flat.fill(0.08);
  check(std::abs(la::bond(flat, 0.08, 5, 0).convexity - 20.18) < 0.01, "convexity");

  std::mt19937_64 random(1);
  std::normal_distribution<double> normal(0, 0.01);
  std::vector<double> moves(10007 * la::kFactors);
  for (double& x : moves) x = normal(random);
  const auto one = la::pnl_full(flat, 0.2, 3, moves.data(), 10007, 1);
  for (int threads = 2; threads <= la::kMaxThreads; ++threads)
    check(one == la::pnl_full(flat, 0.2, 3, moves.data(), 10007, threads), "threads change the answer");

  constexpr int runs = 50000;
  std::vector<std::uint8_t> bytes(512);
  for (int i = 0; i < runs; ++i) {
    for (std::size_t j = 0; j < bytes.size(); j += 8) {
      const std::uint64_t word = random();
      std::memcpy(&bytes[j], &word, 8);
    }
    LLVMFuzzerTestOneInput(bytes.data(), random() % bytes.size());
  }
  std::printf("self-check passed, %d random inputs\n", runs);
}
#endif
