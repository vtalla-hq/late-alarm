// Pricing for Late Alarm: a par yield curve, Treasury notes, Black-Scholes options and the standard book.
// Units and signs are in docs/CONTRACT.md. Bad input throws std::invalid_argument, which Python sees as ValueError.
#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <limits>
#include <numbers>
#include <stdexcept>
#include <thread>
#include <utility>
#include <vector>

namespace late_alarm {

constexpr int kYields = 8, kHalfYears = 20, kFactors = 10, kMaxThreads = 4;
constexpr double kPutDays = 30.0, kYear = 365.0;

using Yields = std::array<double, kYields>;  // 3m, 6m, 1y, 2y, 3y, 5y, 7y, 10y

inline void require(bool ok, const char* message) {
  if (!ok) throw std::invalid_argument(message);
}

inline double finite(double x) {
  require(std::isfinite(x), "no finite answer for this input");
  return x;
}

inline void require_finite(const Yields& par) {
  for (double y : par) require(std::isfinite(y), "yields must be finite");
}

// A number with its first and second derivative along one direction. Running the pricing code on Jets instead of
// doubles gives exact sensitivities, so the shortcut and full repricing can't use different formulas.
struct Jet {
  double v, d = 0, dd = 0;
  Jet(double value = 0, double first = 0, double second = 0) : v(value), d(first), dd(second) {}
  // f(this), given f, f' and f'' at v
  Jet chain(double f, double f1, double f2) const { return {f, f1 * d, f2 * d * d + f1 * dd}; }
};
inline Jet operator+(Jet a, Jet b) { return {a.v + b.v, a.d + b.d, a.dd + b.dd}; }
inline Jet operator-(Jet a, Jet b) { return {a.v - b.v, a.d - b.d, a.dd - b.dd}; }
inline Jet operator*(Jet a, Jet b) { return {a.v * b.v, a.d * b.v + a.v * b.d, a.dd * b.v + 2 * a.d * b.d + a.v * b.dd}; }
inline Jet operator/(Jet a, Jet b) { return a * b.chain(1 / b.v, -1 / (b.v * b.v), 2 / (b.v * b.v * b.v)); }
inline Jet exp(Jet a) { double e = std::exp(a.v); return a.chain(e, e, e); }
inline Jet log(Jet a) { return a.chain(std::log(a.v), 1 / a.v, -1 / (a.v * a.v)); }
inline Jet sqrt(Jet a) { double s = std::sqrt(a.v); return a.chain(s, 0.5 / s, -0.25 / (s * a.v)); }

inline double norm_pdf(double x) { return std::exp(-0.5 * x * x) / std::sqrt(2 * std::numbers::pi); }
inline double norm_cdf(double x) { return 0.5 * std::erfc(-x / std::numbers::sqrt2); }
inline Jet norm_cdf(Jet x) { double p = norm_pdf(x.v); return x.chain(norm_cdf(x.v), p, -x.v * p); }

inline double value(double x) { return x; }
inline double value(Jet x) { return x.v; }

// ---- Yield curve ----

// Logs of the discount factors at 3 months and at every half year (half[0] is today). A curve that doesn't exist has
// a NaN at 10 years, or at 3 months.
template <class T>
struct Curve {
  T quarter;
  std::array<T, kHalfYears + 1> half;
};

struct ParWeight { int left; double right; };

// Half year n lies between published maturities `left` and `left + 1`, a share `right` of the way.
constexpr auto kParWeights = [] {
  constexpr std::array<int, kYields> node{0, 1, 2, 4, 6, 10, 14, 20};  // in half years; 3 months isn't used here
  std::array<ParWeight, kHalfYears + 1> w{};
  for (int n = 1, k = 1; n <= kHalfYears; ++n) {
    if (n > node[k + 1]) ++k;
    w[n] = {k, double(n - node[k]) / (node[k + 1] - node[k])};
  }
  return w;
}();

template <class T>
Curve<T> make_curve(const std::array<T, kYields>& par) {
  using std::log;
  constexpr double nan = std::numeric_limits<double>::quiet_NaN();
  auto log_or_nan = [](T d) { return value(d) > 0 ? log(d) : T(nan); };
  Curve<T> curve;
  curve.quarter = log_or_nan(1.0 / (1.0 + 0.25 * par[0]));
  curve.half[0] = 0.0;
  T annuity = 0.0;
  for (int n = 1; n <= kHalfYears; ++n) {
    auto [k, w] = kParWeights[n];
    T coupon = 0.5 * ((1 - w) * par[k] + w * par[k + 1]);
    // A par bond is worth 1 = coupon * (annuity + discount) + discount
    T discount = (1.0 - coupon * annuity) / (1.0 + coupon);
    curve.half[n] = log_or_nan(discount);
    annuity = value(discount) > 0 ? annuity + discount : T(nan);
  }
  return curve;
}

template <class T>
void require_curve(const Curve<T>& curve) {
  require(std::isfinite(value(curve.quarter)) && std::isfinite(value(curve.half[kHalfYears])),
          "no positive discount factors fit these par yields");
}

// Value of cash[1..count], where cash[n] is paid n half years from the last coupon date and `since`, below half a
// year, has passed after that date.
template <class T>
T present_value(const Curve<T>& curve, const double* cash, int count, T since) {
  using std::exp;
  T first = value(since) <= 0.25 ? (1.0 - 4.0 * since) * curve.half[1] + 4.0 * since * curve.quarter
                                 : 4.0 * (0.5 - since) * curve.quarter;
  T total = cash[1] * exp(first);
  for (int n = 2; n <= count; ++n)
    total = total + cash[n] * exp((1.0 - 2.0 * since) * curve.half[n] + 2.0 * since * curve.half[n - 1]);
  return total;
}

struct ZeroCurve { std::array<double, kHalfYears + 1> times, discounts; };

inline ZeroCurve zero_curve(const Yields& par) {
  require_finite(par);
  auto curve = make_curve(par);
  require_curve(curve);
  ZeroCurve out;
  out.times[0] = 0.25;
  out.discounts[0] = finite(std::exp(curve.quarter));
  for (int n = 1; n <= kHalfYears; ++n) {
    out.times[n] = 0.5 * n;
    out.discounts[n] = finite(std::exp(curve.half[n]));
  }
  return out;
}

// ---- Treasury notes ----

struct Bond { double price, duration, convexity, dv01; };

// A note with `coupon` a year on 100, `maturity` years when issued, issued `age` years ago. Duration and convexity
// are the usual ones, with respect to the note's own yield.
inline Bond bond(const Yields& par, double coupon, double maturity, double age) {
  require_finite(par);
  require(std::isfinite(coupon), "coupon must be finite");
  require(maturity >= 0.5 && maturity <= 10 && 2 * maturity == std::floor(2 * maturity),
          "maturity must be a whole number of half years, up to 10 years");
  require(age >= 0 && age < maturity, "age must be from 0 to below maturity");
  const int paid = int(2 * age);  // coupons already paid; one due today counts as paid
  const int count = int(2 * maturity) - paid;
  const double since = age - 0.5 * paid;
  std::array<double, kHalfYears + 1> cash{};
  for (int n = 1; n <= count; ++n) cash[n] = 50 * coupon;
  cash[count] += 100;

  std::array<Jet, kYields> shifted;
  for (int k = 0; k < kYields; ++k) shifted[k] = {par[k], 1};
  auto curve = make_curve(shifted);
  require_curve(curve);
  const Jet price = present_value(curve, cash.data(), count, Jet(since));
  require(std::isfinite(price.v) && price.v > 0, "no finite price for this input");

  // Newton's method for the continuous yield x, on the log of the price: nearly a straight line, so it can't run away
  double x = 0;
  auto log_price = [&](double yield) {
    Jet sum = 0;
    for (int n = 1; n <= count; ++n) sum = sum + cash[n] * exp(Jet(yield, 1) * Jet(-(0.5 * n - since)));
    return log(sum);
  };
  for (int i = 0; i < 50; ++i) {
    Jet at = log_price(x);
    x -= (at.v - std::log(price.v)) / at.d;
  }
  require(std::abs(log_price(x).v - std::log(price.v)) < 1e-10, "no yield found for this note");

  const double growth = std::exp(x / 2);  // 1 + yield / 2
  double duration = 0, convexity = 0;
  for (int n = 1; n <= count; ++n) {
    const double t = 0.5 * n - since, share = cash[n] * std::exp(-x * t) / price.v;
    duration += share * t / growth;
    convexity += share * t * (t + 0.5) / (growth * growth);
  }
  return {price.v, finite(duration), finite(convexity), finite(-1e-4 * price.d)};
}

// ---- European options, Black-Scholes, no dividends ----

template <class T>
T option_price(bool is_call, T spot, double strike, T time, T rate, T vol) {
  using std::exp, std::log, std::sqrt;
  const double side = is_call ? 1 : -1;
  const T discounted = strike * exp(-1.0 * rate * time);
  const T total = value(vol) > 0 && value(time) > 0 ? vol * sqrt(time) : T(0);
  if (!(value(total) > 0)) {  // nothing random is left
    const T payoff = side * (spot - discounted);
    return value(payoff) > 0 ? payoff : T(0);
  }
  const T d1 = (log(spot / strike) + rate * time) / total + 0.5 * total;
  const T d2 = d1 - total;
  return side * (spot * norm_cdf(side * d1) - discounted * norm_cdf(side * d2));
}

inline void require_option(double spot, double strike, double time, double rate) {
  require(std::isfinite(spot) && spot > 0 && std::isfinite(strike) && strike > 0, "spot and strike must be positive");
  require(std::isfinite(time) && time >= 0, "time must be 0 or more");
  require(std::isfinite(rate), "rate must be finite");
}

struct Option { double price, delta, gamma, vega, theta, rho; };

// vega and rho are per 1.00 of vol or rate, theta is per year of time passing. With time or vol 0 the price has a kink
// at the strike: there delta is the average of both sides, and gamma, infinite in the limit, is given as 0.
inline Option option(bool is_call, double spot, double strike, double time, double rate, double vol) {
  require_option(spot, strike, time, rate);
  require(std::isfinite(vol) && vol >= 0, "vol must be 0 or more");
  const double side = is_call ? 1 : -1;
  const double root = std::sqrt(time), total = vol * root, discounted = strike * std::exp(-rate * time);
  const double ahead = std::log(spot / strike) + rate * time;
  double d1, d2;
  if (total > 0) {
    d1 = ahead / total + 0.5 * total;
    d2 = d1 - total;
  } else {
    d1 = d2 = ahead == 0 ? 0 : std::copysign(std::numeric_limits<double>::infinity(), ahead);
  }
  const double density = norm_pdf(d1), exercised = discounted * norm_cdf(side * d2);
  Option out{option_price(is_call, spot, strike, time, rate, vol),
             side * norm_cdf(side * d1),
             total > 0 ? density / (spot * total) : 0,
             spot * density * root,
             (total > 0 ? -spot * density * vol / (2 * root) : 0) - side * rate * exercised,
             side * time * exercised};
  for (double x : {out.price, out.delta, out.gamma, out.vega, out.theta, out.rho}) finite(x);
  return out;
}

inline double implied_vol(bool is_call, double price, double spot, double strike, double time, double rate) {
  require_option(spot, strike, time, rate);
  require(std::isfinite(price) && time > 0, "implied vol needs a finite price and time above 0");
  auto at = [&](double vol) { return finite(option_price(is_call, spot, strike, time, rate, vol)); };
  double low = 0, high = finite(80 / std::sqrt(time));  // at 80 standard deviations the price is at its upper limit
  if (price == at(low)) return 0;
  require(price > at(low) && price < at(high), "no vol gives this price");
  // Halve the range until no double is left inside. The price never falls as vol rises, so this can't miss.
  for (;;) {
    const double middle = 0.5 * (low + high);
    if (middle <= low || middle >= high) return high;
    (at(middle) < price ? low : high) = middle;
  }
}

// ---- The standard book ----

// Set on the evening the yields and vol are from: 20 of 2, 5 and 10 year notes at par, 40 of index at 100, short one
// put on the index at 100.
struct Book {
  std::array<double, kHalfYears + 1> cash{};
  double strike;
  Book(const Yields& par, double vol) : strike(100 * std::exp(-vol * std::sqrt(kPutDays / kYear))) {
    for (auto [count, yield] : {std::pair{4, par[3]}, {10, par[5]}, {20, par[7]}}) {
      for (int n = 1; n <= count; ++n) cash[n] += 20 * yield / 2;
      cash[count] += 20;
    }
  }

  template <class T>
  T value(const std::array<T, kYields>& par, T index, T vol, T elapsed) const {
    using std::log;
    const T notes = present_value(make_curve(par), cash.data(), kHalfYears, elapsed);
    const T rate = 4.0 * log(1.0 + 0.25 * par[0]);
    return notes + 0.4 * index - option_price(false, index, strike, kPutDays / kYear - elapsed, rate, vol);
  }
};

inline void require_book(const Yields& par, double vol) {
  require_finite(par);
  require(std::isfinite(vol) && vol > 0, "vol must be above 0");
  require_curve(make_curve(par));
}

// In this order: the index's simple return, the change in vol, the 8 yield changes, time in years.
struct Sensitivities { std::array<double, kFactors + 1> first, second; };

inline Sensitivities sensitivities(const Yields& par, double vol) {
  require_book(par, vol);
  const Book book(par, vol);
  Sensitivities out;
  for (int i = 0; i <= kFactors; ++i) {
    auto along = [i](int factor, double scale = 1) { return i == factor ? scale : 0.0; };
    std::array<Jet, kYields> yields;
    for (int k = 0; k < kYields; ++k) yields[k] = {par[k], along(2 + k)};
    const Jet v = book.value(yields, Jet(100, along(0, 100)), Jet(vol, along(1)), Jet(0, along(kFactors)));
    out.first[i] = finite(v.d);
    out.second[i] = finite(v.dd);
  }
  return out;
}

// Runs pnl(move) for each row of moves[n][10]. Every row is worked out on its own, so threads can't change a bit.
// A move that isn't finite gives NaN here and is refused at the end, because a thread can't throw to its caller.
template <class F>
std::vector<double> each_move(const double* moves, std::size_t n, int threads, F pnl) {
  require(threads >= 1 && threads <= kMaxThreads, "threads must be from 1 to 4");
  std::vector<double> out(n);
  // Starting a thread costs about as much as 100 moves
  const std::size_t parts = std::min<std::size_t>(threads, 1 + n / 1000);
  auto run = [&](std::size_t part) {
    for (std::size_t i = n * part / parts; i < n * (part + 1) / parts; ++i) {
      const double* move = moves + i * kFactors;
      const bool usable = std::all_of(move, move + kFactors, [](double x) { return std::isfinite(x); });
      out[i] = usable ? pnl(move) : std::numeric_limits<double>::quiet_NaN();
    }
  };
  {
    std::vector<std::jthread> others;
    for (std::size_t part = 1; part < parts; ++part) others.emplace_back(run, part);
    run(0);
  }
  for (double x : out) finite(x);
  return out;
}

inline double years(int days) {
  require(days >= 0 && days <= kPutDays, "days must be from 0 to 30, the life of the put");
  return days / kYear;
}

inline std::vector<double> pnl_full(const Yields& par, double vol, int days, const double* moves, std::size_t n,
                                    int threads) {
  require_book(par, vol);
  const double elapsed = years(days);
  const Book book(par, vol);
  const double before = book.value(par, 100.0, vol, 0.0);
  return each_move(moves, n, threads, [&](const double* move) {
    Yields moved;
    for (int k = 0; k < kYields; ++k) moved[k] = par[k] + move[2 + k];
    return book.value(moved, 100 * std::exp(move[0]), vol * std::exp(move[1]), elapsed) - before;
  });
}

inline std::vector<double> pnl_shortcut(const Yields& par, double vol, int days, const double* moves, std::size_t n,
                                        int threads) {
  const Sensitivities s = sensitivities(par, vol);
  const double elapsed = years(days);
  return each_move(moves, n, threads, [&](const double* move) {
    std::array<double, kFactors + 1> x;
    x[0] = std::expm1(move[0]);
    x[1] = vol * std::expm1(move[1]);
    std::copy(move + 2, move + kFactors, x.begin() + 2);
    x[kFactors] = elapsed;
    double sum = 0;
    for (int i = 0; i <= kFactors; ++i) sum += x[i] * (s.first[i] + 0.5 * s.second[i] * x[i]);
    return sum;
  });
}

}  // namespace late_alarm
