"""Curve, notes and options against published numbers, QuantLib and their own rules. Sources: docs/PRICING.md."""

import math

import numpy as np
import pytest

from late_alarm import _core

CURVE = [0.052, 0.051, 0.048, 0.043, 0.041, 0.040, 0.041, 0.042]  # made up
NODES = [0.25, 0.5, 1, 2, 3, 5, 7, 10]


def flat(y):
    return [y] * 8


# ---- Published worked examples ----


def test_option_prices_match_hull_example_15_6():
    call, put = (_core.option(c, 42, 40, 0.5, 0.1, 0.2)["price"] for c in (True, False))
    assert call == pytest.approx(4.759422, abs=5e-7)
    assert put == pytest.approx(0.8085994, abs=5e-8)


def test_implied_vol_matches_kohn_section_5():
    # The notes price off a forward of 57.7 with rate 0, which is the same as a spot of 57.7
    first_guess = _core.option(True, 57.7, 55, 1, 0, 0.2)
    assert first_guess["price"] == pytest.approx(5.9664, abs=5e-5)
    assert first_guess["vega"] == pytest.approx(21.7290, abs=5e-5)
    assert _core.implied_vol(True, 7.6273, 57.7, 55, 1, 0) == pytest.approx(0.2760, abs=5e-5)


def test_aged_note_matches_treasury_regulation():
    # 31 CFR 356 app. B, II.D: 14 of 181 days since the last coupon, price 100.098321 with 0.367403 accrued.
    # Treasury uses simple interest up to the first coupon and we use the curve's daily compounding: up to 0.01 apart.
    price = _core.bond(flat(0.0954), 0.095, 10, 14 / 181 / 2)["price"]
    assert price == pytest.approx(100.098321, abs=0.01)
    assert price - 0.367403 == pytest.approx(99.730918, abs=0.01)


@pytest.mark.parametrize(
    "y, coupon, years, key, printed, half_unit",
    [
        # Carpenter, "Convexity", p. 8: the 10-year zero at 6%
        (0.06, 0, 10, "price", 55.3676, 5e-5),
        (0.06, 0, 10, "duration", 9.70874, 5e-6),
        (0.06, 0, 10, "convexity", 98.9726, 5e-5),
        # Ritchken, ch. 9, sections 9.3, 9.5 and 9.6
        (0.09, 0.09, 4, "duration", 3.297, 1.5e-3),  # the source rounds to 6.89 / 1.045 / 2 on the way
        (0.08, 0.08, 5, "convexity", 20.18, 1e-2),  # and to 80.75 / 4 here
        (0.10, 0.10, 5, "dv01", 0.0386, 5e-5),
    ],
)
def test_note_matches_published(y, coupon, years, key, printed, half_unit):
    assert _core.bond(flat(y), coupon, years, 0)[key] == pytest.approx(printed, abs=half_unit)


def test_bootstrap_matches_wikipedia_example():
    # Zero rates of 4% and 4.3% at 6 months and 1 year and a 4.5% par yield at 18 months give 4.51% at 18 months
    d1, d2 = 1.02**-1, 1.0215**-2
    one_year = 2 * (1 - d2) / (d1 + d2)
    par = [0.04, 0.04, one_year, 0.09 - one_year, 0.045, 0.045, 0.045, 0.045]  # 18 months is halfway from 1y to 2y
    times, discounts = _core.zero_curve(par)
    assert discounts[times == 1] == pytest.approx(d2, abs=1e-12)
    assert 2 * (discounts[times == 1.5] ** (-1 / 3) - 1) == pytest.approx(0.0451, abs=5e-5)


# ---- QuantLib, a separate implementation. CI installs it for this test alone ----


@pytest.fixture(scope="module")
def ql():
    return pytest.importorskip("QuantLib")


def test_options_match_quantlib(ql):
    rng = np.random.default_rng(1)
    for _ in range(500):
        spot, strike = rng.uniform(50, 150, 2)
        time, rate, vol = rng.uniform(0.01, 2), rng.uniform(-0.03, 0.12), rng.uniform(0.05, 1)
        is_call = bool(rng.integers(2))
        df = math.exp(-rate * time)
        payoff = ql.PlainVanillaPayoff(ql.Option.Call if is_call else ql.Option.Put, strike)
        theirs = ql.BlackCalculator(payoff, spot / df, vol * math.sqrt(time), df)
        ours = _core.option(is_call, spot, strike, time, rate, vol)
        expected = {
            "price": theirs.value(),
            "delta": theirs.delta(spot),
            "gamma": theirs.gamma(spot),
            "vega": theirs.vega(time),
            "theta": theirs.theta(spot, time),
            "rho": theirs.rho(time),
        }
        assert ours == pytest.approx(expected, rel=1e-9, abs=1e-9)


def test_curve_and_notes_match_quantlib(ql):
    # 30/360 months make every half year exactly 0.5, so times agree with ours
    today, none, months = ql.Date(15, 1, 2026), ql.NullCalendar(), ql.Thirty360(ql.Thirty360.BondBasis)
    ql.Settings.instance().evaluationDate = today

    def note(coupon, start, half_years):
        schedule = ql.Schedule(start, start + ql.Period(6 * half_years, ql.Months), ql.Period(ql.Semiannual), none,
                               ql.Unadjusted, ql.Unadjusted, ql.DateGeneration.Forward, False)  # fmt: skip
        return schedule, ql.FixedRateBond(0, 100.0, schedule, [coupon], months)

    helpers = [ql.DepositRateHelper(CURVE[0], ql.Period(3, ql.Months), 0, none, ql.Unadjusted, False, months)]
    for n in range(1, 21):
        par = float(np.interp(n / 2, NODES, CURVE))
        quote = ql.QuoteHandle(ql.SimpleQuote(100.0))
        helpers.append(ql.FixedRateBondHelper(quote, 0, 100.0, note(par, today, n)[0], [par], months))
    curve = ql.PiecewiseLogLinearDiscount(today, helpers, months)
    times, discounts = _core.zero_curve(CURVE)
    assert discounts == pytest.approx([curve.discount(float(t)) for t in times], abs=1e-9)

    engine = ql.DiscountingBondEngine(ql.YieldTermStructureHandle(curve))
    for age in (0, 1, 4, 7):  # months, so both sides of the 3-month node and a paid coupon
        for half_years in (4, 10, 20):
            _, theirs = note(0.05, today - ql.Period(age, ql.Months), half_years)
            theirs.setPricingEngine(engine)
            ours = _core.bond(CURVE, 0.05, half_years / 2, age / 12)
            assert ours["price"] == pytest.approx(theirs.NPV(), abs=1e-7)
            y = ql.InterestRate(2 * (math.exp(_continuous_yield(ours["price"], half_years, age) / 2) - 1), months,
                                ql.Compounded, ql.Semiannual)  # fmt: skip
            duration = ql.BondFunctions.duration(theirs, y, ql.Duration.Modified, today)
            assert ours["duration"] == pytest.approx(duration, abs=1e-7)
            assert ours["convexity"] == pytest.approx(ql.BondFunctions.convexity(theirs, y, today), abs=1e-6)


def _continuous_yield(price, half_years, age):
    from scipy.optimize import brentq

    times = np.arange(1, half_years + 1) / 2 - age / 12
    cash = np.full(half_years, 2.5) + 100 * (np.arange(1, half_years + 1) == half_years)
    return brentq(lambda x: (cash * np.exp(-x * times))[times > 0].sum() - price, -1, 1, xtol=1e-14)


# ---- Curve and notes: own rules ----


@pytest.mark.parametrize("par", [CURVE, flat(0.0), flat(-0.01), [0.001, 0.002, 0.01, 0.03, 0.05, 0.08, 0.1, 0.12]])
def test_par_bonds_reprice_to_100(par):
    _, discounts = _core.zero_curve(par)
    assert 100 * (1 + par[0] / 4) * discounts[0] == pytest.approx(100, abs=1e-10)
    for years, y in list(zip(NODES, par))[1:]:
        paid = discounts[1 : int(2 * years) + 1]
        assert 100 * (y / 2 * paid.sum() + paid[-1]) == pytest.approx(100, abs=1e-10)
        assert _core.bond(par, y, years, 0)["price"] == pytest.approx(100, abs=1e-10)


def test_note_risk_matches_repricing():
    for maturity, age in [(2, 0), (5, 0.1), (10, 0.4), (10, 3.3)]:
        def price(shift, maturity=maturity, age=age):
            return _core.bond([y + shift for y in CURVE], 0.05, maturity, age)["price"]

        h = 1e-5
        slope = (price(h) - price(-h)) / (2 * h)
        assert _core.bond(CURVE, 0.05, maturity, age)["dv01"] == pytest.approx(-slope * 1e-4, rel=1e-7)


def test_note_around_a_coupon_date():
    just_before = _core.bond(CURVE, 0.05, 5, 0.5 - 1e-12)["price"]
    just_after = _core.bond(CURVE, 0.05, 5, 0.5)["price"]
    assert just_before - just_after == pytest.approx(2.5, abs=1e-9)


# ---- Options: own rules ----

CASES = [
    (spot, strike, time, rate, vol)
    for spot in (80, 100, 130)
    for strike in (90, 100)
    for time in (0.02, 30 / 365, 2)
    for rate in (-0.01, 0.05)
    for vol in (0.1, 0.6)
]


@pytest.mark.parametrize("case", CASES)
def test_put_call_parity(case):
    spot, strike, time, rate, _ = case
    call, put = _core.option(True, *case)["price"], _core.option(False, *case)["price"]
    assert call - put == pytest.approx(spot - strike * math.exp(-rate * time), abs=1e-11)


@pytest.mark.parametrize("is_call", [True, False])
@pytest.mark.parametrize("case", CASES)
def test_greeks_match_differences(is_call, case):
    greeks = _core.option(is_call, *case)

    def slope(position, step, of="price"):
        up, down = list(case), list(case)
        up[position] += step
        down[position] -= step
        return (_core.option(is_call, *up)[of] - _core.option(is_call, *down)[of]) / (2 * step)

    assert greeks["delta"] == pytest.approx(slope(0, 1e-4), abs=1e-7)
    assert greeks["gamma"] == pytest.approx(slope(0, 1e-4, "delta"), abs=1e-7)
    assert greeks["theta"] == pytest.approx(-slope(2, 1e-6), abs=1e-5)
    assert greeks["rho"] == pytest.approx(slope(3, 1e-5), abs=1e-5)
    assert greeks["vega"] == pytest.approx(slope(4, 1e-5), abs=1e-5)


@pytest.mark.parametrize("is_call", [True, False])
@pytest.mark.parametrize("case", CASES)
def test_implied_vol_round_trip(is_call, case):
    o = _core.option(is_call, *case)
    vol = _core.implied_vol(is_call, o["price"], *case[:4])
    assert _core.option(is_call, *case[:4], vol)["price"] == pytest.approx(o["price"], abs=1e-12)
    if o["vega"] > 1e-4:  # with less, many vols give the same price to the last digit
        assert vol == pytest.approx(case[4], abs=1e-9)


def test_implied_vol_can_be_huge():
    price = _core.option(True, 100, 100, 1, 0, 10)["price"]
    assert _core.implied_vol(True, price, 100, 100, 1, 0) == pytest.approx(10, abs=1e-6)


def test_option_limits():
    for time, vol in [(0, 0.2), (0.5, 0), (0, 0)]:
        for spot in (90, 110):
            call, put = _core.option(True, spot, 100, time, 0.05, vol), _core.option(False, spot, 100, time, 0.05, vol)
            ahead = spot - 100 * math.exp(-0.05 * time)
            assert (call["price"], put["price"]) == pytest.approx((max(ahead, 0), max(-ahead, 0)), abs=1e-12)
            assert (call["delta"], put["delta"]) == ((1, 0) if ahead > 0 else (0, -1))
            assert call["gamma"] == call["vega"] == 0
        # At the strike the price has a kink, and delta is the average of both sides
        call, put = _core.option(True, 100, 100, time, 0, vol), _core.option(False, 100, 100, time, 0, vol)
        assert (call["delta"], put["delta"], call["gamma"]) == (0.5, -0.5, 0)
    # The limits are where the formula is heading
    near = _core.option(True, 110, 100, 0.5, 0.05, 1e-3)
    assert near == pytest.approx(_core.option(True, 110, 100, 0.5, 0.05, 0), abs=1e-9)
    # Deep in and out of the money
    assert _core.option(True, 1e4, 100, 0.5, 0.05, 0.2)["price"] == pytest.approx(1e4 - 100 * math.exp(-0.025), abs=1e-9)
    assert _core.option(True, 1, 100, 0.5, 0.05, 0.2)["price"] == pytest.approx(0, abs=1e-12)


def test_option_price_directions():
    def prices(is_call, position, values):
        return [_core.option(is_call, *[v if i == position else x for i, x in enumerate((100, 100, 0.5, 0.03, 0.2))])
                ["price"] for v in values]  # fmt: skip

    spots, vols = np.linspace(50, 200, 40), np.linspace(0, 2, 40)
    assert np.all(np.diff(prices(True, 0, spots)) > 0) and np.all(np.diff(prices(False, 0, spots)) < 0)
    assert np.all(np.diff(prices(True, 1, spots)) < 0) and np.all(np.diff(prices(False, 1, spots)) > 0)
    assert np.all(np.diff(prices(True, 4, vols)) > 0) and np.all(np.diff(prices(False, 4, vols)) > 0)


# ---- Refusals ----

NAN, INF = math.nan, math.inf


@pytest.mark.parametrize(
    "call",
    [
        lambda: _core.zero_curve(CURVE[:7]),
        lambda: _core.zero_curve([CURVE]),
        lambda: _core.zero_curve([NAN] + CURVE[1:]),
        lambda: _core.zero_curve(CURVE[:7] + [0.6]),  # so steep that the 10-year discount factor would be negative
        lambda: _core.zero_curve([-5.0] + CURVE[1:]),
        lambda: _core.bond(CURVE, NAN, 5, 0),
        lambda: _core.bond(CURVE, -0.5, 5, 0),  # worth less than nothing
        lambda: _core.bond(CURVE, 0.05, 5.2, 0),
        lambda: _core.bond(CURVE, 0.05, 10.5, 0),
        lambda: _core.bond(CURVE, 0.05, 5, 5),
        lambda: _core.bond(CURVE, 0.05, 5, -0.1),
        lambda: _core.bond(CURVE, 0.05, NAN, 0),
        lambda: _core.option(True, 0, 100, 1, 0, 0.2),
        lambda: _core.option(True, 100, -1, 1, 0, 0.2),
        lambda: _core.option(True, 100, 100, -1, 0, 0.2),
        lambda: _core.option(True, 100, 100, 1, INF, 0.2),
        lambda: _core.option(True, 100, 100, 1, 0, -0.2),
        lambda: _core.option(True, 100, 100, 1, 0, NAN),
        lambda: _core.implied_vol(True, 101, 100, 100, 1, 0),  # a call is never worth more than the index
        lambda: _core.implied_vol(True, 9, 110, 100, 1, 0),  # nor less than exercising it
        lambda: _core.implied_vol(False, NAN, 100, 100, 1, 0),
        lambda: _core.implied_vol(True, 5, 100, 100, 0, 0),
    ],
)
def test_bad_input_raises(call):
    with pytest.raises(ValueError):
        call()
