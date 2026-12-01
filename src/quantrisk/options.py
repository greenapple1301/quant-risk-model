"""
Option pricing under risk-neutral valuation.

Three methods are implemented independently - analytic Black-Scholes, a
Cox-Ross-Rubinstein binomial tree, and Monte Carlo. This is not redundancy.
Each has a regime where it is the only usable method, and running all three
on the same European option is what proves the implementations are right:

    Black-Scholes  exact, European only, closed form
    Binomial       handles early exercise; converges to BS as steps increase
    Monte Carlo    handles path dependence; converges at rate 1/sqrt(N)

The convergence of the second and third onto the first is the test.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import stats


# --------------------------------------------------------------------------
# Black-Scholes
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class BlackScholesResult:
    price: float
    delta: float
    gamma: float
    vega: float
    theta: float
    rho: float

    def as_dict(self) -> dict:
        return {
            "price": self.price, "delta": self.delta, "gamma": self.gamma,
            "vega": self.vega, "theta": self.theta, "rho": self.rho,
        }


def black_scholes(
    S: float, K: float, T: float, r: float, sigma: float,
    q: float = 0.0, option: str = "call",
) -> BlackScholesResult:
    """
    Black-Scholes-Merton price and Greeks for a European option.

    Parameters are the standard ones: spot, strike, time to maturity in
    years, continuously compounded risk-free rate, volatility, and a
    continuous dividend yield.

    Greeks are returned in the conventions a risk report uses, not the raw
    partial derivatives:

        vega  per 1 percentage point of volatility
        theta per calendar day
        rho   per 1 percentage point of rate
    """
    if T <= 0:
        intrinsic = max(S - K, 0.0) if option == "call" else max(K - S, 0.0)
        return BlackScholesResult(intrinsic, 0.0, 0.0, 0.0, 0.0, 0.0)
    if sigma <= 0:
        raise ValueError("sigma must be positive")

    sqrtT = np.sqrt(T)
    d1 = (np.log(S / K) + (r - q + 0.5 * sigma**2) * T) / (sigma * sqrtT)
    d2 = d1 - sigma * sqrtT

    Nd1, Nd2 = stats.norm.cdf(d1), stats.norm.cdf(d2)
    nd1 = stats.norm.pdf(d1)
    disc_r, disc_q = np.exp(-r * T), np.exp(-q * T)

    if option == "call":
        price = S * disc_q * Nd1 - K * disc_r * Nd2
        delta = disc_q * Nd1
        theta = (
            -S * disc_q * nd1 * sigma / (2 * sqrtT)
            - r * K * disc_r * Nd2
            + q * S * disc_q * Nd1
        )
        rho = K * T * disc_r * Nd2
    elif option == "put":
        price = K * disc_r * stats.norm.cdf(-d2) - S * disc_q * stats.norm.cdf(-d1)
        delta = -disc_q * stats.norm.cdf(-d1)
        theta = (
            -S * disc_q * nd1 * sigma / (2 * sqrtT)
            + r * K * disc_r * stats.norm.cdf(-d2)
            - q * S * disc_q * stats.norm.cdf(-d1)
        )
        rho = -K * T * disc_r * stats.norm.cdf(-d2)
    else:
        raise ValueError("option must be 'call' or 'put'")

    gamma = disc_q * nd1 / (S * sigma * sqrtT)
    vega = S * disc_q * nd1 * sqrtT

    return BlackScholesResult(
        price=float(price),
        delta=float(delta),
        gamma=float(gamma),
        vega=float(vega / 100.0),
        theta=float(theta / 365.0),
        rho=float(rho / 100.0),
    )


def implied_volatility(
    price: float, S: float, K: float, T: float, r: float,
    q: float = 0.0, option: str = "call",
    tol: float = 1e-8, max_iter: int = 100,
) -> float:
    """
    Implied volatility by Newton-Raphson on vega, with a bisection fallback.

    Newton is fast but can diverge for deep in- or out-of-the-money options
    where vega is nearly zero. Falling back to bisection rather than
    returning a diverged value is the difference between a function that is
    usable in production and one that quietly returns nonsense.
    """
    lo, hi = 1e-6, 5.0
    sigma = 0.2

    for _ in range(max_iter):
        res = black_scholes(S, K, T, r, sigma, q, option)
        diff = res.price - price
        if abs(diff) < tol:
            return sigma
        vega_raw = res.vega * 100.0
        if vega_raw < 1e-10:
            break
        step = diff / vega_raw
        new_sigma = sigma - step
        if not (lo < new_sigma < hi):
            break
        sigma = new_sigma
    else:
        return sigma

    # bisection fallback
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        p = black_scholes(S, K, T, r, mid, q, option).price
        if abs(p - price) < tol:
            return mid
        if p < price:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


# --------------------------------------------------------------------------
# Binomial tree
# --------------------------------------------------------------------------
@dataclass
class BinomialResult:
    price: float
    n_steps: int
    exercise_boundary: np.ndarray  # (n_steps,) critical spot, NaN where never optimal
    times: np.ndarray


def binomial_tree(
    S: float, K: float, T: float, r: float, sigma: float,
    n_steps: int = 500, q: float = 0.0,
    option: str = "put", american: bool = True,
) -> BinomialResult:
    """
    Cox-Ross-Rubinstein binomial tree.

    u = exp(sigma sqrt(dt)), d = 1/u, and the risk-neutral probability
    p = (exp((r-q) dt) - d) / (u - d).

    For an American option the value at each node is the greater of
    continuation value and immediate exercise. The set of nodes where
    exercise wins traces the early-exercise boundary, which is returned
    because it is the economically interesting output - it is the answer to
    "how far in the money does this have to go before I should exercise".

    An American call on a non-dividend-paying stock is never exercised early,
    so the boundary is empty and the price equals the European one. That is a
    correctness check, not a limitation.
    """
    dt = T / n_steps
    u = np.exp(sigma * np.sqrt(dt))
    d = 1.0 / u
    disc = np.exp(-r * dt)
    p = (np.exp((r - q) * dt) - d) / (u - d)

    if not (0.0 < p < 1.0):
        raise ValueError(
            f"risk-neutral probability {p:.4f} outside (0,1); "
            "increase n_steps or check parameters"
        )

    j = np.arange(n_steps + 1)
    spot = S * u**j * d ** (n_steps - j)
    values = np.maximum(spot - K, 0.0) if option == "call" else np.maximum(K - spot, 0.0)

    boundary = np.full(n_steps, np.nan)

    for i in range(n_steps - 1, -1, -1):
        j = np.arange(i + 1)
        spot = S * u**j * d ** (i - j)
        values = disc * (p * values[1 : i + 2] + (1 - p) * values[0 : i + 1])

        if american:
            intrinsic = (
                np.maximum(spot - K, 0.0) if option == "call"
                else np.maximum(K - spot, 0.0)
            )
            exercise = intrinsic > values
            if exercise.any():
                # boundary = the most extreme spot at which exercise is optimal
                if option == "put":
                    boundary[i] = spot[exercise].max()
                else:
                    boundary[i] = spot[exercise].min()
            values = np.maximum(values, intrinsic)

    return BinomialResult(
        price=float(values[0]),
        n_steps=n_steps,
        exercise_boundary=boundary,
        times=np.arange(n_steps) * dt,
    )


# --------------------------------------------------------------------------
# Monte Carlo
# --------------------------------------------------------------------------
@dataclass
class MonteCarloResult:
    price: float
    std_error: float
    n_paths: int
    ci_low: float
    ci_high: float
    variance_reduction: float  # ratio of naive to controlled variance


def monte_carlo_european(
    S: float, K: float, T: float, r: float, sigma: float,
    n_paths: int = 200_000, q: float = 0.0, option: str = "call",
    seed: int = 0, antithetic: bool = True, control_variate: bool = True,
) -> MonteCarloResult:
    """
    Monte Carlo price with antithetic variates and a control variate.

    The terminal stock price itself is used as the control, since its
    risk-neutral expectation is known exactly:  E[S_T] = S exp((r-q)T).
    The optimal control coefficient is estimated from the sample as
    beta = Cov(payoff, S_T) / Var(S_T).

    Reporting the standard error alongside the price is the entire point.
    A Monte Carlo price without one is an unfalsifiable number.
    """
    rng = np.random.default_rng(seed)
    n = n_paths // 2 if antithetic else n_paths
    z = rng.standard_normal(n)
    if antithetic:
        z = np.concatenate([z, -z])

    drift = (r - q - 0.5 * sigma**2) * T
    ST = S * np.exp(drift + sigma * np.sqrt(T) * z)
    payoff = np.maximum(ST - K, 0.0) if option == "call" else np.maximum(K - ST, 0.0)
    disc_payoff = np.exp(-r * T) * payoff

    naive_var = disc_payoff.var(ddof=1)

    if control_variate:
        expected_ST = S * np.exp((r - q) * T)
        # Estimating beta on the same sample it corrects induces a small
        # negative bias, because beta is correlated with the sample mean.
        # An independent pilot sample removes it: the estimator is then
        # exactly unbiased, at the cost of a few thousand extra paths.
        pilot_rng = np.random.default_rng(seed + 987_654_321)
        zp = pilot_rng.standard_normal(max(5_000, n_paths // 20))
        STp = S * np.exp(drift + sigma * np.sqrt(T) * zp)
        pp = np.maximum(STp - K, 0.0) if option == "call" else np.maximum(K - STp, 0.0)
        dpp = np.exp(-r * T) * pp
        cov = np.cov(dpp, STp, ddof=1)
        beta = cov[0, 1] / cov[1, 1]
        controlled = disc_payoff - beta * (ST - expected_ST)
    else:
        controlled = disc_payoff

    price = float(controlled.mean())
    se = float(controlled.std(ddof=1) / np.sqrt(controlled.size))
    vr = float(naive_var / controlled.var(ddof=1)) if control_variate else 1.0

    return MonteCarloResult(
        price=price,
        std_error=se,
        n_paths=int(controlled.size),
        ci_low=price - 1.96 * se,
        ci_high=price + 1.96 * se,
        variance_reduction=vr,
    )


def put_call_parity_gap(
    S: float, K: float, T: float, r: float, sigma: float, q: float = 0.0
) -> float:
    """
    Residual of put-call parity:  C - P - S e^{-qT} + K e^{-rT}.

    Must be zero to machine precision for a correct Black-Scholes
    implementation. Any drift here means a sign error in the formulae.
    """
    c = black_scholes(S, K, T, r, sigma, q, "call").price
    p = black_scholes(S, K, T, r, sigma, q, "put").price
    return float(c - p - S * np.exp(-q * T) + K * np.exp(-r * T))
