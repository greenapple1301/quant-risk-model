"""
Validation tests.

Every method here has a closed-form or theoretical result it must reproduce.
These tests pin them all:

    put-call parity            exact to machine precision
    binomial -> Black-Scholes  O(1/n) convergence
    Monte Carlo -> BS          within its own stated confidence interval
    American call = European   when there are no dividends
    affine bond prices         P(0,0)=1, monotone decreasing in T
    CIR positivity             under the Feller condition
    effective duration         bounded above by 1/kappa

Run with:  pytest -q
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from quantrisk import (  # noqa: E402
    CIR,
    Vasicek,
    binomial_tree,
    black_scholes,
    bond_risk,
    implied_volatility,
    monte_carlo_european,
    put_call_parity_gap,
)

S, K, T, R, SIG = 100.0, 100.0, 1.0, 0.05, 0.20


# --------------------------------------------------------------------------
# Black-Scholes
# --------------------------------------------------------------------------
def test_textbook_price():
    """The standard benchmark: at-the-money, 1 year, 5% rate, 20% vol."""
    assert black_scholes(S, K, T, R, SIG, option="call").price == pytest.approx(
        10.450583572, rel=1e-9
    )
    assert black_scholes(S, K, T, R, SIG, option="put").price == pytest.approx(
        5.573526022, rel=1e-9
    )


@pytest.mark.parametrize("spot", [60.0, 90.0, 100.0, 110.0, 160.0])
@pytest.mark.parametrize("vol", [0.05, 0.20, 0.80])
def test_put_call_parity(spot, vol):
    assert put_call_parity_gap(spot, K, T, R, vol) == pytest.approx(0.0, abs=1e-10)


def test_greeks_match_numerical_derivatives():
    """Analytic Greeks against central differences on the price."""
    h = 1e-5
    g = black_scholes(S, K, T, R, SIG, option="call")

    d_num = (
        black_scholes(S + h, K, T, R, SIG, option="call").price
        - black_scholes(S - h, K, T, R, SIG, option="call").price
    ) / (2 * h)
    assert g.delta == pytest.approx(d_num, rel=1e-6)

    gam_num = (
        black_scholes(S + h, K, T, R, SIG, option="call").price
        - 2 * g.price
        + black_scholes(S - h, K, T, R, SIG, option="call").price
    ) / h**2
    assert g.gamma == pytest.approx(gam_num, rel=1e-3)

    v_num = (
        black_scholes(S, K, T, R, SIG + h, option="call").price
        - black_scholes(S, K, T, R, SIG - h, option="call").price
    ) / (2 * h)
    assert g.vega * 100 == pytest.approx(v_num, rel=1e-6)


def test_deep_itm_call_approaches_forward_minus_discounted_strike():
    p = black_scholes(300.0, K, T, R, 0.05, option="call").price
    assert p == pytest.approx(300.0 - K * np.exp(-R * T), rel=1e-6)


@pytest.mark.parametrize("vol", [0.08, 0.25, 0.60, 1.2])
def test_implied_vol_roundtrip(vol):
    price = black_scholes(S, K, T, R, vol, option="call").price
    assert implied_volatility(price, S, K, T, R, option="call") == pytest.approx(vol, abs=1e-6)


# --------------------------------------------------------------------------
# Binomial
# --------------------------------------------------------------------------
def test_binomial_converges_at_order_one_over_n():
    """Doubling the steps must roughly halve the error."""
    exact = black_scholes(S, K, T, R, SIG, option="call").price
    errs = [
        abs(binomial_tree(S, K, T, R, SIG, n_steps=n, option="call",
                          american=False).price - exact)
        for n in (500, 1000, 2000, 4000)
    ]
    ratios = [errs[i] / errs[i + 1] for i in range(len(errs) - 1)]
    for r in ratios:
        assert 1.7 < r < 2.3


def test_american_call_equals_european_without_dividends():
    """
    A textbook result: early exercise of a call on a non-dividend-paying
    stock is never optimal, so the two prices must be bit-identical at the
    same step count.
    """
    for n in (200, 800):
        a = binomial_tree(S, K, T, R, SIG, n_steps=n, option="call", american=True).price
        e = binomial_tree(S, K, T, R, SIG, n_steps=n, option="call", american=False).price
        assert a == pytest.approx(e, abs=1e-12)


def test_american_put_exceeds_european():
    a = binomial_tree(S, K, T, R, SIG, n_steps=1000, option="put", american=True).price
    e = black_scholes(S, K, T, R, SIG, option="put").price
    assert a > e
    assert a - e == pytest.approx(0.5167, abs=2e-3)


def test_exercise_boundary_is_below_strike_and_rises_to_it():
    """The boundary must sit below the strike and approach it at expiry."""
    res = binomial_tree(S, K, T, R, SIG, n_steps=600, option="put", american=True)
    b = res.exercise_boundary
    ok = ~np.isnan(b)
    assert ok.sum() > 100
    assert np.all(b[ok] <= K)
    assert b[ok][-1] > b[ok][0]


# --------------------------------------------------------------------------
# Monte Carlo
# --------------------------------------------------------------------------
def test_monte_carlo_within_its_own_confidence_interval():
    """
    Across 20 seeds, the analytic price should fall inside the reported 95%
    interval roughly 95% of the time. Requiring at least 16 of 20 catches an
    estimator whose standard error is wrong without being flaky.
    """
    exact = black_scholes(S, K, T, R, SIG, option="call").price
    hits = 0
    for seed in range(20):
        m = monte_carlo_european(S, K, T, R, SIG, n_paths=100_000,
                                 option="call", seed=seed)
        hits += int(m.ci_low <= exact <= m.ci_high)
    assert hits >= 16


def test_control_variate_reduces_variance():
    m = monte_carlo_european(S, K, T, R, SIG, n_paths=100_000, option="call", seed=3)
    assert m.variance_reduction > 3.0


# --------------------------------------------------------------------------
# Rate models
# --------------------------------------------------------------------------
@pytest.fixture
def models():
    return Vasicek(0.30, 0.045, 0.015), CIR(0.30, 0.045, 0.060)


def test_zero_maturity_bond_is_par(models):
    for m in models:
        assert float(m.bond_price(0.03, 1e-10)[0]) == pytest.approx(1.0, abs=1e-8)


def test_bond_prices_decrease_with_maturity(models):
    Tg = np.linspace(0.1, 30, 60)
    for m in models:
        p = m.bond_price(0.03, Tg)
        assert np.all(np.diff(p) < 0)


def test_bond_prices_decrease_with_short_rate(models):
    for m in models:
        assert float(m.bond_price(0.06, 10.0)[0]) < float(m.bond_price(0.01, 10.0)[0])


def test_feller_condition(models):
    _, cir = models
    assert cir.feller_ok
    assert not CIR(0.05, 0.02, 0.20).feller_ok


def test_cir_stays_positive_under_feller(models):
    _, cir = models
    sim = cir.simulate(0.03, 10.0, 1040, 500, seed=5)
    assert (sim < -1e-9).mean() < 0.001


def test_vasicek_admits_negative_rates():
    """Not a bug - a documented property of the Gaussian model."""
    v = Vasicek(0.30, 0.01, 0.030)
    sim = v.simulate(0.005, 10.0, 520, 2000, seed=5)
    assert (sim < 0).mean() > 0.01


def test_vasicek_simulation_matches_stationary_moments():
    """Exact simulation must reproduce the model's stationary distribution."""
    v = Vasicek(0.5, 0.04, 0.02)
    sim = v.simulate(0.04, 60.0, 6000, 3000, seed=1)
    tail = sim[:, -1500:]
    assert tail.mean() == pytest.approx(v.theta, abs=2e-3)
    stat_sd = v.sigma / np.sqrt(2 * v.kappa)
    assert tail.std() == pytest.approx(stat_sd, rel=0.10)


def test_effective_duration_bounded_by_one_over_kappa(models):
    """
    Under a one-factor mean-reverting model, sensitivity to the short rate is
    capped: B(T) = (1 - e^{-kT})/k -> 1/k. So no bond, however long, has an
    effective duration above 1/kappa. This is why a 30-year bond shows an
    effective duration near 3 when kappa = 0.3.
    """
    vas, _ = models
    cap = 1.0 / vas.kappa
    for maturity in (5.0, 10.0, 30.0, 50.0):
        br = bond_risk(vas, 0.03, coupon_rate=0.05, maturity=maturity)
        assert br.effective_duration < cap


def test_macaulay_duration_below_maturity(models):
    for m in models:
        br = bond_risk(m, 0.03, coupon_rate=0.05, maturity=10.0)
        assert 0 < br.macaulay_duration < 10.0


def test_zero_coupon_macaulay_equals_maturity(models):
    """A zero-coupon bond's Macaulay duration is exactly its maturity."""
    for m in models:
        br = bond_risk(m, 0.03, coupon_rate=0.0, maturity=10.0, freq=1)
        assert br.macaulay_duration == pytest.approx(10.0, rel=1e-9)
