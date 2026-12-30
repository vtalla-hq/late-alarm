"""The standard book: full repricing, sensitivities and the shortcut."""

import math
import threading
import time

import numpy as np
import pytest

from late_alarm import _core

CURVE = np.array([0.052, 0.051, 0.048, 0.043, 0.041, 0.040, 0.041, 0.042])  # made up
VOL = 0.18


def some_moves(n, seed=1):
    size = np.array([0.02, 0.08] + [0.001] * 8)
    return np.random.default_rng(seed).normal(size=(n, 10)) * size


def one(factor, size):
    move = np.zeros((1, 10))
    move[0, factor] = size
    return move


def by_hand(days, move):
    """The same profit put together from bond() and option(), following HYPOTHESES.md line by line."""
    moved, age = CURVE + move[2:], days / 365
    strike = 100 * math.exp(-VOL * math.sqrt(30 / 365))

    def put(index, days_left, y3m, vol):
        return _core.option(False, index, strike, days_left / 365, 4 * math.log(1 + y3m / 4), vol)["price"]

    profit = 40 * (math.exp(move[0]) - 1)
    for years, node in ((2, 3), (5, 5), (10, 7)):
        profit += 0.2 * (_core.bond(moved, CURVE[node], years, age)["price"] - 100)
    after = put(100 * math.exp(move[0]), 30 - days, moved[0], VOL * math.exp(move[1]))
    return profit - (after - put(100, 30, CURVE[0], VOL))


@pytest.mark.parametrize("days", [0, 1, 3, 30])
def test_full_repricing_matches_its_parts(days):
    moves = some_moves(20)
    expected = [by_hand(days, m) for m in moves]
    assert _core.pnl_full(CURVE, VOL, days, moves) == pytest.approx(expected, abs=1e-11)


def test_nothing_happens_nothing_changes():
    assert _core.pnl_full(CURVE, VOL, 0, np.zeros((1, 10)))[0] == pytest.approx(0, abs=1e-12)
    assert _core.pnl_shortcut(CURVE, VOL, 0, np.zeros((1, 10)))[0] == 0


def test_sensitivities_match_repricing():
    first, second = _core.sensitivities(CURVE, VOL)
    assert first.shape == second.shape == (11,)

    def pnl(factor, x):
        if factor == 0:
            x = math.log1p(x)  # the index's simple return
        if factor == 1:
            x = math.log1p(x / VOL)  # the change in vol
        return _core.pnl_full(CURVE, VOL, 0, one(factor, x))[0]

    for i in range(10):
        h = 1e-4
        up, down, up2, down2 = (pnl(i, k * h) for k in (1, -1, 2, -2))
        assert first[i] == pytest.approx((8 * (up - down) - (up2 - down2)) / (12 * h), abs=1e-6), i
        assert second[i] == pytest.approx((16 * (up + down) - (up2 + down2)) / (12 * h**2), abs=1e-3), i

    # Days are whole numbers, so differentiate the polynomial through the first 9
    values = [_core.pnl_full(CURVE, VOL, d, np.zeros((1, 10)))[0] for d in range(9)]
    poly = np.polynomial.Polynomial.fit(np.arange(9) / 365, values, 8)
    assert first[10] == pytest.approx(poly.deriv(1)(0), rel=1e-6)
    assert second[10] == pytest.approx(poly.deriv(2)(0), rel=1e-4)


def test_option_part_of_sensitivities_matches_greeks():
    first, second = _core.sensitivities(CURVE, VOL)
    put = _core.option(False, 100, 100 * math.exp(-VOL * math.sqrt(30 / 365)), 30 / 365,
                       4 * math.log(1 + CURVE[0] / 4), VOL)  # fmt: skip
    assert first[0] == pytest.approx(40 - 100 * put["delta"], abs=1e-10)
    assert second[0] == pytest.approx(-(100**2) * put["gamma"], abs=1e-9)
    assert first[1] == pytest.approx(-put["vega"], abs=1e-10)
    assert first[2] == pytest.approx(-put["rho"] / (1 + CURVE[0] / 4), abs=1e-10)


def test_shortcut_is_the_stated_formula():
    first, second = _core.sensitivities(CURVE, VOL)
    moves = some_moves(50)
    x = np.column_stack([np.expm1(moves[:, 0]), VOL * np.expm1(moves[:, 1]), moves[:, 2:], np.full(50, 3 / 365)])
    expected = x @ first + 0.5 * x**2 @ second
    assert _core.pnl_shortcut(CURVE, VOL, 3, moves) == pytest.approx(expected, abs=1e-12)


@pytest.mark.parametrize("factor, size", [(0, 0.004), (1, 0.05), (5, 0.004), (9, 0.004)])
def test_shortcut_misses_only_the_third_order(factor, size):
    def miss(h):
        move = one(factor, h)
        return _core.pnl_full(CURVE, VOL, 0, move)[0] - _core.pnl_shortcut(CURVE, VOL, 0, move)[0]

    assert miss(size) / miss(size / 2) == pytest.approx(8, rel=0.15)


@pytest.mark.parametrize("pnl", [_core.pnl_full, _core.pnl_shortcut])
def test_threads_do_not_change_a_bit(pnl):
    moves = some_moves(10007)
    alone = pnl(CURVE, VOL, 1, moves, threads=1)
    assert np.all(alone != 0)
    for threads in (2, 3, 4):
        assert pnl(CURVE, VOL, 1, moves, threads=threads).tobytes() == alone.tobytes()
    assert pnl(CURVE, VOL, 1, moves[5000:5001])[0] == alone[5000]


def test_other_python_threads_keep_running():
    worker = threading.Thread(target=_core.pnl_full, args=(CURVE, VOL, 1, some_moves(300_000), 1))
    worker.start()
    ticks = 0
    while worker.is_alive():
        time.sleep(0.001)
        ticks += 1
    assert ticks > 5


def test_negative_yields_work():
    moves = np.zeros((1, 10))
    moves[0, 2:] = -0.06
    assert _core.pnl_full(CURVE, VOL, 1, moves)[0] == pytest.approx(by_hand(1, moves[0]), abs=1e-11)


def test_a_loss_when_the_index_falls_and_when_yields_rise():
    crash, rise = one(0, -0.2), one(9, 0.01)
    assert _core.pnl_full(CURVE, VOL, 1, crash)[0] < 40 * math.expm1(-0.2)  # the short put adds to the loss
    assert _core.pnl_full(CURVE, VOL, 0, rise)[0] < 0


NO_CURVE = one(9, 0.6)


@pytest.mark.parametrize("pnl", [_core.pnl_full, _core.pnl_shortcut])
@pytest.mark.parametrize(
    "par, vol, days, moves, threads",
    [
        (CURVE[:5], VOL, 1, some_moves(1), 1),
        (CURVE * math.nan, VOL, 1, some_moves(1), 1),
        (CURVE + NO_CURVE[0, 2:], VOL, 1, some_moves(1), 1),
        (CURVE, 0, 1, some_moves(1), 1),
        (CURVE, math.nan, 1, some_moves(1), 1),
        (CURVE, VOL, -1, some_moves(1), 1),
        (CURVE, VOL, 31, some_moves(1), 1),
        (CURVE, VOL, 1, some_moves(1)[:, :9], 1),
        (CURVE, VOL, 1, some_moves(1)[0], 1),
        (CURVE, VOL, 1, some_moves(1) * math.nan, 1),
        (CURVE, VOL, 1, some_moves(1), 0),
        (CURVE, VOL, 1, some_moves(1), 5),
    ],
)
def test_bad_input_raises(pnl, par, vol, days, moves, threads):
    with pytest.raises(ValueError):
        pnl(par, vol, days, moves, threads)


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
@pytest.mark.parametrize("factor", range(10))
def test_one_number_that_is_not_finite_raises(factor, bad):
    moves = some_moves(4000)
    moves[3999, factor] = bad
    for pnl in (_core.pnl_full, _core.pnl_shortcut):
        for days in (1, 30):  # at 30 days the put has run out, and its price no longer reads the volatility
            with pytest.raises(ValueError):
                pnl(CURVE, VOL, days, moves)


def test_a_move_with_no_curve_raises_from_any_thread():
    moves = some_moves(4000)
    moves[3999] = NO_CURVE
    with pytest.raises(ValueError):
        _core.pnl_full(CURVE, VOL, 1, moves)


def test_no_moves_no_profits():
    assert _core.pnl_full(CURVE, VOL, 1, np.empty((0, 10))).shape == (0,)
