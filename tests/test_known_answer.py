"""One small market where the true risk is known. scripts/check_method.py does the same with many full-length ones."""

import importlib.util
from pathlib import Path

import numpy as np
import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "check_method.py"


@pytest.fixture(scope="module")
def result():
    spec = importlib.util.spec_from_file_location("check_method", SCRIPT)
    check_method = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check_method)
    return check_method.check_true_model(seed=20261228, days=5000, first=1001, draws=2000)


def test_the_true_model_passes(result):
    true = result["tests"]["true"]
    assert not true["kupiec"]["rejected"]
    assert true["es_ratio"] == pytest.approx(1, abs=0.15)


def test_a_model_30_percent_too_low_is_caught(result):
    too_low = result["tests"]["too_low"]
    assert too_low["kupiec"]["rejected"]
    assert too_low["share_beaten"] > 0.02


def test_the_true_model_is_on_time_and_the_needed_level_is_near_the_truth(result):
    assert len(result["late"]) >= 3
    assert np.mean(result["late"]) < 3
    assert np.mean(result["needed_against_true"]) == pytest.approx(1, abs=0.25)
