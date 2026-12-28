import pytest

from late_alarm import _core


def test_normal_distribution_function_matches_printed_table():
    assert _core.norm_cdf(1.96) == pytest.approx(0.9750021, abs=1e-7)
