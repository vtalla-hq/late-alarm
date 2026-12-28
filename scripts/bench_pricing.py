"""Time full repricing of the book in C++, plain Python and NumPy, on the same made-up moves.

uv run --no-sync python scripts/bench_pricing.py
"""

import math
import os
import platform
import statistics
import time
from itertools import pairwise
from pathlib import Path

import numpy as np
from scipy.special import ndtr

from late_alarm import _core

PAR = [0.052, 0.051, 0.048, 0.043, 0.041, 0.040, 0.041, 0.042]
VOL, DAYS, MOVES, TOLERANCE = 0.18, 1, 25_000, 1e-10
NODES = [1, 2, 4, 6, 10, 14, 20]  # half years with a published par yield
WEIGHTS = [
    next((k + 1, (n - a) / (b - a)) for k, (a, b) in enumerate(pairwise(NODES)) if n <= b) for n in range(1, 21)
]
CASH = [20 * sum(PAR[k] / 2 * (n <= m) + (n == m) for m, k in ((4, 3), (10, 5), (20, 7))) for n in range(1, 21)]
STRIKE = 100 * math.exp(-VOL * math.sqrt(30 / 365))


def python_value(par, index, vol, elapsed):
    quarter, back = 1 / (1 + par[0] / 4), 2 * elapsed
    notes = annuity = 0.0
    previous = 1.0
    for (k, w), cash in zip(WEIGHTS, CASH):
        coupon = ((1 - w) * par[k] + w * par[k + 1]) / 2
        discount = (1 - coupon * annuity) / (1 + coupon)
        annuity += discount
        if previous == 1.0:
            notes += cash * discount ** (1 - 2 * back) * quarter ** (2 * back)
        else:
            notes += cash * discount * (previous / discount) ** back
        previous = discount
    left = 30 / 365 - elapsed
    total, paid = vol * math.sqrt(left), STRIKE * quarter ** (4 * left)
    d1 = math.log(index / paid) / total + total / 2
    put = paid * math.erfc((d1 - total) / math.sqrt(2)) / 2 - index * math.erfc(d1 / math.sqrt(2)) / 2
    return notes + 0.4 * index - put


def python(moves):
    before, elapsed = python_value(PAR, 100, VOL, 0), DAYS / 365
    return [
        python_value([y + dy for y, dy in zip(PAR, m[2:])], 100 * math.exp(m[0]), VOL * math.exp(m[1]), elapsed)
        - before
        for m in moves
    ]


def numpy_value(par, index, vol, elapsed):
    quarter, back = 1 / (1 + par[0] / 4), 2 * elapsed
    notes, annuity, previous = 0.0, 0.0, None
    for (k, w), cash in zip(WEIGHTS, CASH):
        coupon = ((1 - w) * par[k] + w * par[k + 1]) / 2
        discount = (1 - coupon * annuity) / (1 + coupon)
        annuity = annuity + discount
        if previous is None:
            notes = cash * discount ** (1 - 2 * back) * quarter ** (2 * back)
        else:
            notes = notes + cash * discount * (previous / discount) ** back
        previous = discount
    left = 30 / 365 - elapsed
    total, paid = vol * math.sqrt(left), STRIKE * quarter ** (4 * left)
    d1 = np.log(index / paid) / total + total / 2
    return notes + 0.4 * index - (paid * ndtr(total - d1) - index * ndtr(-d1))


def numpy(moves):
    m = moves.T
    before = numpy_value(np.array(PAR), 100, VOL, 0)
    return numpy_value(np.array(PAR)[:, None] + m[2:], 100 * np.exp(m[0]), VOL * np.exp(m[1]), DAYS / 365) - before


def times(f, repeats):
    f()  # warm up
    out = []
    for _ in range(repeats):
        start = time.perf_counter()
        f()
        out.append(1000 * (time.perf_counter() - start))
    return out


def main():
    moves = np.random.default_rng(20261228).normal(size=(MOVES, 10)) * ([0.01, 0.05] + [0.0006] * 8)
    rows = moves.tolist()  # plain Python is faster on plain floats than on NumPy ones
    runs = {
        "plain Python": (lambda: python(rows), 7),
        "NumPy": (lambda: numpy(moves), 51),
        "C++, 1 thread": (lambda: _core.pnl_full(PAR, VOL, DAYS, moves, 1), 51),
        "C++, 4 threads": (lambda: _core.pnl_full(PAR, VOL, DAYS, moves, 4), 51),
    }
    answers = {name: np.asarray(f()) for name, (f, _) in runs.items()}
    gap = max(np.abs(a - answers["C++, 1 thread"]).max() for a in answers.values())
    assert gap < TOLERANCE, f"the versions disagree by {gap}"

    info = Path("/proc/cpuinfo").read_text().splitlines()
    cpu = next((line.split(":")[1].strip() for line in info if line.startswith("model name")), "unknown CPU")
    print(f"{cpu}, {os.cpu_count()} logical cores, {platform.platform()}, Python {platform.python_version()}")
    print(f"load average {os.getloadavg()[0]:.1f}; {MOVES} moves, {DAYS} day; largest difference {gap:.1e}")
    print(f"{'':15}{'median ms':>10}{'min':>9}{'max':>9}{'runs':>6}{'vs Python':>11}{'vs NumPy':>10}")
    timed = {name: times(f, repeats) for name, (f, repeats) in runs.items()}
    medians = {name: statistics.median(t) for name, t in timed.items()}
    for name, t in timed.items():
        m = medians[name]
        print(f"{name:15}{m:10.2f}{min(t):9.2f}{max(t):9.2f}{len(t):6}"
              f"{medians['plain Python'] / m:10.1f}x{medians['NumPy'] / m:9.1f}x")  # fmt: skip


if __name__ == "__main__":
    main()
