"""
Short-rate models, bond pricing and interest-rate risk.

Two one-factor models are implemented, both affine, so zero-coupon bond
prices have closed form:

    Vasicek   dr = kappa (theta - r) dt + sigma dW
    CIR       dr = kappa (theta - r) dt + sigma sqrt(r) dW

The difference matters and is the reason both are here. Vasicek is Gaussian,
so it is tractable and it permits negative rates. CIR scales volatility by
sqrt(r), so rates stay non-negative provided the Feller condition
2 kappa theta > sigma^2 holds - and the code checks that rather than
assuming it.

Duration is computed two ways: the textbook cash-flow-weighted measure, which
assumes a parallel shift in a flat yield curve, and an effective duration
computed by repricing the bond under the model with the short rate bumped.
They disagree, and the size of the disagreement is the point.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


# --------------------------------------------------------------------------
# Affine model machinery
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Vasicek:
    kappa: float  # mean-reversion speed
    theta: float  # long-run mean level
    sigma: float  # absolute volatility

    def bond_price(self, r0: float, T: float | np.ndarray) -> np.ndarray:
        """
        Zero-coupon bond price P(0, T) = A(T) exp(-B(T) r0).

        B(T) = (1 - e^{-kappa T}) / kappa
        ln A(T) = (B - T)(kappa^2 theta - sigma^2/2)/kappa^2 - sigma^2 B^2/(4 kappa)
        """
        T = np.atleast_1d(np.asarray(T, dtype=float))
        k, th, s = self.kappa, self.theta, self.sigma
        B = (1.0 - np.exp(-k * T)) / k
        lnA = (B - T) * (k**2 * th - 0.5 * s**2) / k**2 - (s**2 * B**2) / (4 * k)
        return np.exp(lnA - B * r0)

    def yield_curve(self, r0: float, T: np.ndarray) -> np.ndarray:
        """Continuously compounded spot yields implied by the model."""
        T = np.atleast_1d(np.asarray(T, dtype=float))
        return -np.log(self.bond_price(r0, T)) / T

    def simulate(self, r0: float, T: float, n_steps: int, n_paths: int,
                 seed: int = 0) -> np.ndarray:
        """
        Exact simulation. Vasicek has a known Gaussian transition density, so
        there is no discretisation error - unlike an Euler scheme.

        r(t+dt) | r(t) ~ N( theta + (r-theta)e^{-kappa dt},
                            sigma^2 (1 - e^{-2 kappa dt}) / (2 kappa) )
        """
        rng = np.random.default_rng(seed)
        dt = T / n_steps
        k, th, s = self.kappa, self.theta, self.sigma
        a = np.exp(-k * dt)
        sd = s * np.sqrt((1 - a**2) / (2 * k))

        paths = np.empty((n_paths, n_steps + 1))
        paths[:, 0] = r0
        for i in range(n_steps):
            paths[:, i + 1] = (
                th + (paths[:, i] - th) * a + sd * rng.standard_normal(n_paths)
            )
        return paths

    @property
    def feller_ok(self) -> bool:
        return True  # not applicable; Vasicek permits negative rates by design


@dataclass(frozen=True)
class CIR:
    kappa: float
    theta: float
    sigma: float

    @property
    def feller_ok(self) -> bool:
        """2 kappa theta > sigma^2 keeps the short rate strictly positive."""
        return 2 * self.kappa * self.theta > self.sigma**2

    def bond_price(self, r0: float, T: float | np.ndarray) -> np.ndarray:
        """
        P(0,T) = A(T) exp(-B(T) r0) with

            gamma = sqrt(kappa^2 + 2 sigma^2)
            B = 2(e^{gamma T} - 1) / ((gamma+kappa)(e^{gamma T}-1) + 2 gamma)
            A = [ 2 gamma e^{(kappa+gamma)T/2} /
                  ((gamma+kappa)(e^{gamma T}-1) + 2 gamma) ]^{2 kappa theta / sigma^2}
        """
        T = np.atleast_1d(np.asarray(T, dtype=float))
        k, th, s = self.kappa, self.theta, self.sigma
        g = np.sqrt(k**2 + 2 * s**2)
        eg = np.exp(g * T)
        den = (g + k) * (eg - 1.0) + 2 * g
        B = 2 * (eg - 1.0) / den
        A = (2 * g * np.exp((k + g) * T / 2.0) / den) ** (2 * k * th / s**2)
        return A * np.exp(-B * r0)

    def yield_curve(self, r0: float, T: np.ndarray) -> np.ndarray:
        T = np.atleast_1d(np.asarray(T, dtype=float))
        return -np.log(self.bond_price(r0, T)) / T

    def simulate(self, r0: float, T: float, n_steps: int, n_paths: int,
                 seed: int = 0) -> np.ndarray:
        """
        Full-truncation Euler scheme.

        A naive Euler discretisation of CIR can step to a negative rate, at
        which point sqrt(r) is undefined. Full truncation - using max(r, 0)
        inside both the drift and the diffusion while letting the state go
        negative - is the standard fix and has the smallest documented bias
        of the simple schemes.
        """
        rng = np.random.default_rng(seed)
        dt = T / n_steps
        k, th, s = self.kappa, self.theta, self.sigma
        sqdt = np.sqrt(dt)

        paths = np.empty((n_paths, n_steps + 1))
        paths[:, 0] = r0
        for i in range(n_steps):
            r_pos = np.maximum(paths[:, i], 0.0)
            paths[:, i + 1] = (
                paths[:, i]
                + k * (th - r_pos) * dt
                + s * np.sqrt(r_pos) * sqdt * rng.standard_normal(n_paths)
            )
        return paths


# --------------------------------------------------------------------------
# Coupon bonds
# --------------------------------------------------------------------------
@dataclass
class BondRisk:
    price: float
    macaulay_duration: float
    modified_duration: float
    effective_duration: float
    convexity: float
    ytm: float


def coupon_bond_cashflows(
    face: float, coupon_rate: float, maturity: float, freq: int = 2
) -> tuple[np.ndarray, np.ndarray]:
    """Cash flow times (years) and amounts for a level-coupon bond."""
    n = int(round(maturity * freq))
    times = np.arange(1, n + 1) / freq
    cf = np.full(n, face * coupon_rate / freq)
    cf[-1] += face
    return times, cf


def bond_price_model(model, r0: float, times: np.ndarray, cf: np.ndarray) -> float:
    """Price a bond by discounting each cash flow on the model's own curve."""
    disc = model.bond_price(r0, times)
    return float(np.sum(cf * disc))


def bond_risk(
    model, r0: float, face: float = 100.0, coupon_rate: float = 0.05,
    maturity: float = 10.0, freq: int = 2, bump: float = 1e-4,
) -> BondRisk:
    """
    Price and interest-rate risk measures for a coupon bond.

    Two duration measures are returned deliberately.

    **Macaulay / modified duration** uses the bond's own yield to maturity and
    assumes a parallel shift of a flat curve. It is the textbook measure and
    what most people mean by "duration".

    **Effective duration** reprices the bond under the short-rate model with
    r0 bumped up and down:

        D_eff = (P(-) - P(+)) / (2 P(0) * bump)

    Because a bump to the short rate does *not* shift the model curve in
    parallel - mean reversion damps the effect at the long end - effective
    duration is systematically smaller. Quoting modified duration for a
    portfolio whose risk actually comes from short-rate moves overstates the
    hedge required.
    """
    times, cf = coupon_bond_cashflows(face, coupon_rate, maturity, freq)

    P0 = bond_price_model(model, r0, times, cf)
    P_up = bond_price_model(model, r0 + bump, times, cf)
    P_dn = bond_price_model(model, r0 - bump, times, cf)

    eff_dur = (P_dn - P_up) / (2 * P0 * bump)

    # yield to maturity solving sum cf e^{-y t} = P0
    def price_at_yield(y: float) -> float:
        return float(np.sum(cf * np.exp(-y * times)))

    lo, hi = -0.5, 1.0
    for _ in range(300):
        mid = 0.5 * (lo + hi)
        if price_at_yield(mid) > P0:
            lo = mid
        else:
            hi = mid
    ytm = 0.5 * (lo + hi)

    disc = np.exp(-ytm * times)
    pv = cf * disc
    mac = float(np.sum(times * pv) / np.sum(pv))
    # continuous compounding: modified = Macaulay
    mod = mac
    convexity = float(np.sum(times**2 * pv) / (np.sum(pv)))

    return BondRisk(
        price=P0,
        macaulay_duration=mac,
        modified_duration=mod,
        effective_duration=float(eff_dur),
        convexity=convexity,
        ytm=float(ytm),
    )


def duration_sensitivity(
    model_cls, r0: float, base_params: dict, param: str,
    values: np.ndarray, **bond_kwargs
) -> np.ndarray:
    """
    Effective duration as one model parameter is varied.

    Duration is often treated as a property of the bond. Under a short-rate
    model it is a property of the bond *and* the assumed rate dynamics: a
    faster mean reversion damps the response of long discount factors and
    shortens effective duration even though no cash flow has changed.
    """
    out = np.empty(len(values))
    for i, v in enumerate(values):
        params = dict(base_params)
        params[param] = float(v)
        out[i] = bond_risk(model_cls(**params), r0, **bond_kwargs).effective_duration
    return out
