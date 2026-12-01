"""
Full option pricing and interest-rate risk analysis.

    python examples/run_analysis.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

import sys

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
from quantrisk.plots import (  # noqa: E402
    plot_convergence,
    plot_duration,
    plot_exercise_boundary,
    plot_greeks,
    plot_rate_paths,
    plot_yield_curves,
)

OUT = Path(__file__).resolve().parents[1] / "outputs"

S, K, T, R, SIGMA = 100.0, 100.0, 1.0, 0.05, 0.20


def main() -> None:
    OUT.mkdir(exist_ok=True)
    print("=" * 76)
    print(f"Benchmark contract: S={S} K={K} T={T} r={R:.0%} sigma={SIGMA:.0%}")
    print("=" * 76)

    # ---- 1. three methods, one price -------------------------------------
    bs_c = black_scholes(S, K, T, R, SIGMA, option="call")
    bs_p = black_scholes(S, K, T, R, SIGMA, option="put")
    bino = binomial_tree(S, K, T, R, SIGMA, n_steps=5000, option="call", american=False)
    mc = monte_carlo_european(S, K, T, R, SIGMA, n_paths=500_000, option="call", seed=1)

    print("\nEuropean call, three independent methods:")
    print(f"  Black-Scholes (analytic)      {bs_c.price:.6f}")
    print(f"  Binomial, 5,000 steps         {bino.price:.6f}   "
          f"(err {bino.price - bs_c.price:+.2e})")
    print(f"  Monte Carlo, 500,000 paths    {mc.price:.6f} +/- {mc.std_error:.6f}   "
          f"(95% CI {mc.ci_low:.4f} to {mc.ci_high:.4f})")
    print(f"  variance reduction from controls: x{mc.variance_reduction:.1f}")
    print(f"  put-call parity residual: {put_call_parity_gap(S, K, T, R, SIGMA):.2e}")

    print("\nGreeks (call):")
    for k, v in bs_c.as_dict().items():
        print(f"  {k:<7}{v:>12.6f}")
    print(f"  implied vol recovered from price: "
          f"{implied_volatility(bs_c.price, S, K, T, R, option='call'):.8f}")

    # ---- 2. American early exercise --------------------------------------
    am_p = binomial_tree(S, K, T, R, SIGMA, n_steps=5000, option="put", american=True)
    am_c = binomial_tree(S, K, T, R, SIGMA, n_steps=5000, option="call", american=True)
    print("\nAmerican options:")
    print(f"  American put   {am_p.price:.6f}   European put {bs_p.price:.6f}   "
          f"early-exercise premium {am_p.price - bs_p.price:.6f}")
    print(f"  American call  {am_c.price:.6f}   equals European "
          f"{abs(am_c.price - bino.price) < 1e-9}  (no dividends, as theory requires)")

    # ---- 3. rate models ---------------------------------------------------
    vas = Vasicek(kappa=0.30, theta=0.045, sigma=0.015)
    cir = CIR(kappa=0.30, theta=0.045, sigma=0.060)
    r0 = 0.03
    print("\nShort-rate models:")
    print(f"  Vasicek(k={vas.kappa}, theta={vas.theta:.1%}, sigma={vas.sigma:.1%})")
    print(f"  CIR    (k={cir.kappa}, theta={cir.theta:.1%}, sigma={cir.sigma:.1%})  "
          f"Feller 2*k*theta={2 * cir.kappa * cir.theta:.5f} vs sigma^2={cir.sigma ** 2:.5f} "
          f"-> {'satisfied' if cir.feller_ok else 'VIOLATED'}")

    mats = [1, 2, 5, 10, 20, 30]
    rows = []
    for m in mats:
        rows.append({
            "maturity": m,
            "vasicek_zcb": float(vas.bond_price(r0, m)[0]),
            "vasicek_yield": float(vas.yield_curve(r0, m)[0]),
            "cir_zcb": float(cir.bond_price(r0, m)[0]),
            "cir_yield": float(cir.yield_curve(r0, m)[0]),
        })
    zcb = pd.DataFrame(rows)
    print("\nZero-coupon bond prices and spot yields (r0 = 3%):")
    print(zcb.to_string(index=False, float_format=lambda v: f"{v:.6f}"))

    # ---- 4. duration ------------------------------------------------------
    rows = []
    for m in [2, 5, 10, 20, 30]:
        for model, name in ((vas, "Vasicek"), (cir, "CIR")):
            br = bond_risk(model, r0, coupon_rate=0.05, maturity=float(m))
            rows.append({
                "model": name, "maturity": m, "price": br.price, "ytm": br.ytm,
                "macaulay": br.macaulay_duration,
                "effective": br.effective_duration,
                "gap_pct": (br.effective_duration / br.macaulay_duration - 1) * 100,
                "convexity": br.convexity,
            })
    dur = pd.DataFrame(rows)
    print("\n5% semi-annual coupon bond, face 100:")
    print(dur.to_string(index=False, float_format=lambda v: f"{v:.4f}"))
    print(f"\nEffective duration is {abs(dur['gap_pct'].mean()):.1f}% below Macaulay "
          "on average — mean reversion damps the long end, so a parallel-shift "
          "measure overstates the hedge required against short-rate moves.")

    # ---- figures ----------------------------------------------------------
    figs = {
        "convergence": plot_convergence(S, K, T, R, SIGMA, str(OUT / "01_convergence.png")),
        "greeks": plot_greeks(K, R, SIGMA, str(OUT / "02_greeks.png")),
        "exercise": plot_exercise_boundary(S, K, T, R, SIGMA, str(OUT / "03_exercise_boundary.png")),
        "curves": plot_yield_curves(vas, cir, str(OUT / "04_yield_curves.png")),
        "paths": plot_rate_paths(vas, cir, r0, str(OUT / "05_rate_paths.png")),
        "duration": plot_duration(vas, cir, r0, str(OUT / "06_duration.png")),
    }

    zcb.to_csv(OUT / "zcb_prices.csv", index=False)
    dur.to_csv(OUT / "duration.csv", index=False)

    summary = {
        "contract": {"S": S, "K": K, "T": T, "r": R, "sigma": SIGMA},
        "european_call": {
            "black_scholes": round(bs_c.price, 8),
            "binomial_5000": round(bino.price, 8),
            "monte_carlo_500k": round(mc.price, 8),
            "mc_std_error": round(mc.std_error, 8),
            "variance_reduction": round(mc.variance_reduction, 3),
            "put_call_parity_residual": put_call_parity_gap(S, K, T, R, SIGMA),
        },
        "greeks_call": {k: round(v, 8) for k, v in bs_c.as_dict().items()},
        "american": {
            "put": round(am_p.price, 8),
            "european_put": round(bs_p.price, 8),
            "early_exercise_premium": round(am_p.price - bs_p.price, 8),
            "call_equals_european": bool(abs(am_c.price - bino.price) < 1e-9),
        },
        "rate_models": {
            "vasicek": {"kappa": vas.kappa, "theta": vas.theta, "sigma": vas.sigma},
            "cir": {"kappa": cir.kappa, "theta": cir.theta, "sigma": cir.sigma,
                    "feller_satisfied": cir.feller_ok},
            "r0": r0,
        },
        "mean_effective_vs_macaulay_pct": round(float(dur["gap_pct"].mean()), 3),
        "figures": figs,
    }
    (OUT / "run_summary.json").write_text(json.dumps(summary, indent=2))
    print(f"\nWrote {len(figs)} figures and 2 CSVs to {OUT}")


if __name__ == "__main__":
    main()
