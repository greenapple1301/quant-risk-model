"""Figures for the quantitative risk toolkit."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from .options import binomial_tree, black_scholes, monte_carlo_european  # noqa: E402
from .rates import CIR, Vasicek, bond_risk, duration_sensitivity  # noqa: E402

INK = "#101820"
TEAL = "#0B6E6E"
OCHRE = "#C9A227"
MUTED = "#5C6771"
GRID = "#DCDFD9"
BAND = "#E3D6AE"


def _style(ax):
    ax.set_facecolor("white")
    ax.grid(True, color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(MUTED)
        ax.spines[s].set_linewidth(0.8)
    ax.tick_params(colors=INK, labelsize=9)


def plot_convergence(S, K, T, r, sigma, path):
    """Binomial and Monte Carlo error against the analytic price."""
    exact = black_scholes(S, K, T, r, sigma, option="call").price

    ns = np.array([25, 50, 100, 200, 400, 800, 1600, 3200, 6400])
    berr = np.array([
        abs(binomial_tree(S, K, T, r, sigma, n_steps=int(n),
                          option="call", american=False).price - exact)
        for n in ns
    ])

    paths = np.array([2_000, 8_000, 32_000, 128_000, 512_000])
    merr, mse = [], []
    for p in paths:
        reps = [monte_carlo_european(S, K, T, r, sigma, n_paths=int(p),
                                     option="call", seed=s).price for s in range(12)]
        merr.append(np.sqrt(np.mean((np.array(reps) - exact) ** 2)))
        mse.append(np.std(reps, ddof=1))

    fig, axes = plt.subplots(1, 2, figsize=(11.4, 4.4), dpi=160)

    axes[0].loglog(ns, berr, marker="o", ms=5, color=TEAL, lw=1.6, label="Binomial error")
    axes[0].loglog(ns, berr[0] * ns[0] / ns, ls="--", color=MUTED, lw=1.1,
                   label="Reference slope $O(1/n)$")
    axes[0].set_xlabel("Tree steps $n$", fontsize=10)
    axes[0].set_ylabel("|Binomial − Black-Scholes|", fontsize=10)
    axes[0].set_title("Binomial converges at order $1/n$", fontsize=11, loc="left", color=INK)
    axes[0].legend(fontsize=8.5, frameon=False)

    axes[1].loglog(paths, merr, marker="o", ms=5, color=TEAL, lw=1.6, label="RMSE over 12 seeds")
    axes[1].loglog(paths, merr[0] * np.sqrt(paths[0] / paths), ls="--", color=MUTED,
                   lw=1.1, label=r"Reference slope $O(1/\sqrt{N})$")
    axes[1].set_xlabel("Monte Carlo paths $N$", fontsize=10)
    axes[1].set_ylabel("RMSE vs analytic price", fontsize=10)
    axes[1].set_title(r"Monte Carlo converges at order $1/\sqrt{N}$",
                      fontsize=11, loc="left", color=INK)
    axes[1].legend(fontsize=8.5, frameon=False)

    for ax in axes:
        _style(ax)
    fig.text(0.01, 0.01,
             f"S={S} K={K} T={T} r={r:.0%} sigma={sigma:.0%} | analytic price {exact:.6f}",
             fontsize=7.5, color=MUTED, family="monospace")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path


def plot_greeks(K, r, sigma, path):
    """Delta and gamma against spot, for three maturities."""
    spots = np.linspace(50, 150, 300)
    mats = [(0.08, "1 month"), (0.5, "6 months"), (2.0, "2 years")]
    colors = [OCHRE, TEAL, INK]

    fig, axes = plt.subplots(1, 2, figsize=(11.4, 4.4), dpi=160)
    for (T, lab), c in zip(mats, colors):
        d = [black_scholes(s, K, T, r, sigma, option="call").delta for s in spots]
        g = [black_scholes(s, K, T, r, sigma, option="call").gamma for s in spots]
        axes[0].plot(spots, d, color=c, lw=1.7, label=lab)
        axes[1].plot(spots, g, color=c, lw=1.7, label=lab)

    for ax, lab, title in (
        (axes[0], "Delta", "Delta steepens into a step function at expiry"),
        (axes[1], "Gamma", "Gamma concentrates at the strike as maturity shortens"),
    ):
        ax.axvline(K, color=MUTED, ls=":", lw=1.0)
        ax.set_xlabel("Spot", fontsize=10)
        ax.set_ylabel(lab, fontsize=10)
        ax.set_title(title, fontsize=11, loc="left", color=INK)
        ax.legend(fontsize=8.5, frameon=False)
        _style(ax)

    fig.text(0.01, 0.01, f"European call | K={K} r={r:.0%} sigma={sigma:.0%}",
             fontsize=7.5, color=MUTED, family="monospace")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path


def plot_exercise_boundary(S, K, T, r, sigma, path):
    """Early-exercise boundary for an American put."""
    res = binomial_tree(S, K, T, r, sigma, n_steps=800, option="put", american=True)
    eu = black_scholes(S, K, T, r, sigma, option="put").price

    fig, ax = plt.subplots(figsize=(9.2, 4.8), dpi=160)
    tau = T - res.times
    b = res.exercise_boundary
    ok = ~np.isnan(b)

    ax.plot(tau[ok], b[ok], color=TEAL, lw=2.0, label="Exercise boundary")
    ax.fill_between(tau[ok], 0, b[ok], color=BAND, alpha=0.55, lw=0,
                    label="Exercise immediately")
    ax.axhline(K, color=MUTED, ls=":", lw=1.1)
    ax.text(T * 0.98, K, f" strike {K}", fontsize=8.5, color=MUTED, va="bottom", ha="right")

    ax.set_xlabel("Time to maturity (years)", fontsize=10)
    ax.set_ylabel("Critical spot price", fontsize=10)
    ax.set_ylim(b[ok].min() * 0.93, K * 1.06)
    ax.invert_xaxis()
    ax.set_title(
        f"American put: exercise below the boundary "
        f"(early-exercise premium {res.price - eu:.4f})",
        fontsize=11, loc="left", color=INK,
    )
    ax.legend(fontsize=8.5, frameon=False, loc="lower left")
    _style(ax)
    fig.text(0.01, 0.01,
             f"K={K} T={T} r={r:.0%} sigma={sigma:.0%} | 800-step CRR tree | "
             f"American {res.price:.4f} vs European {eu:.4f}",
             fontsize=7.5, color=MUTED, family="monospace")
    fig.tight_layout(rect=(0, 0.045, 1, 1))
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path


def plot_yield_curves(vas: Vasicek, cir: CIR, path):
    """Model yield curves from three starting short rates."""
    T = np.linspace(0.08, 30, 250)
    fig, axes = plt.subplots(1, 2, figsize=(11.4, 4.4), dpi=160)
    starts = [(0.01, "$r_0$ = 1%"), (0.03, "$r_0$ = 3%"), (0.06, "$r_0$ = 6%")]
    colors = [OCHRE, TEAL, INK]

    for ax, model, name in ((axes[0], vas, "Vasicek"), (axes[1], cir, "CIR")):
        for (r0, lab), c in zip(starts, colors):
            ax.plot(T, model.yield_curve(r0, T) * 100, color=c, lw=1.7, label=lab)
        ax.axhline(model.theta * 100, color=MUTED, ls="--", lw=1.1)
        ax.text(29, model.theta * 100, f" θ = {model.theta:.1%}", fontsize=8.5,
                color=MUTED, ha="right", va="bottom")
        ax.set_xlabel("Maturity (years)", fontsize=10)
        ax.set_ylabel("Spot yield (%)", fontsize=10)
        ax.set_title(
            f"{name}  (κ={model.kappa}, θ={model.theta:.1%}, σ={model.sigma:.1%})",
            fontsize=11, loc="left", color=INK,
        )
        ax.legend(fontsize=8.5, frameon=False)
        _style(ax)

    fig.text(0.01, 0.01,
             f"Feller condition 2κθ > σ² for CIR: "
             f"{2 * cir.kappa * cir.theta:.5f} > {cir.sigma ** 2:.5f} — "
             f"{'satisfied' if cir.feller_ok else 'VIOLATED'}",
             fontsize=7.5, color=MUTED, family="monospace")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path


def plot_duration(vas: Vasicek, cir: CIR, r0, path, coupon=0.05):
    """Modified versus effective duration, and sensitivity to mean reversion."""
    mats = np.array([2, 3, 5, 7, 10, 15, 20, 30], dtype=float)

    fig, axes = plt.subplots(1, 2, figsize=(11.6, 4.5), dpi=160)

    for model, name, c in ((vas, "Vasicek", TEAL), (cir, "CIR", OCHRE)):
        mod, eff = [], []
        for m in mats:
            br = bond_risk(model, r0, coupon_rate=coupon, maturity=float(m))
            mod.append(br.modified_duration)
            eff.append(br.effective_duration)
        axes[0].plot(mats, mod, color=c, lw=1.7, marker="o", ms=4,
                     label=f"{name} — modified")
        axes[0].plot(mats, eff, color=c, lw=1.7, ls="--", marker="s", ms=4,
                     label=f"{name} — effective")

    axes[0].set_xlabel("Bond maturity (years)", fontsize=10)
    axes[0].set_ylabel("Duration (years)", fontsize=10)
    axes[0].set_title("Modified duration overstates short-rate risk",
                      fontsize=11, loc="left", color=INK)
    axes[0].legend(fontsize=8, frameon=False)

    kappas = np.linspace(0.05, 1.2, 40)
    for maturity, c in ((10.0, TEAL), (30.0, INK)):
        d = duration_sensitivity(
            Vasicek, r0, {"kappa": vas.kappa, "theta": vas.theta, "sigma": vas.sigma},
            "kappa", kappas, coupon_rate=coupon, maturity=maturity,
        )
        axes[1].plot(kappas, d, color=c, lw=1.8, label=f"{maturity:.0f}-year bond")
    axes[1].axvline(vas.kappa, color=MUTED, ls=":", lw=1.1)
    axes[1].text(vas.kappa, axes[1].get_ylim()[1], f" κ = {vas.kappa}",
                 fontsize=8.5, color=MUTED, va="top")
    axes[1].set_xlabel("Mean-reversion speed κ", fontsize=10)
    axes[1].set_ylabel("Effective duration (years)", fontsize=10)
    axes[1].set_title("Duration is a property of the rate dynamics, not just the bond",
                      fontsize=11, loc="left", color=INK)
    axes[1].legend(fontsize=8.5, frameon=False)

    for ax in axes:
        _style(ax)
    fig.text(0.01, 0.01,
             f"{coupon:.0%} semi-annual coupon bond, face 100, r0={r0:.1%}",
             fontsize=7.5, color=MUTED, family="monospace")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path


def plot_rate_paths(vas: Vasicek, cir: CIR, r0, path, n_show=60):
    """Simulated short-rate paths - the reason both models exist."""
    fig, axes = plt.subplots(1, 2, figsize=(11.4, 4.3), dpi=160)
    T, steps, paths_n = 10.0, 520, 4000
    t = np.linspace(0, T, steps + 1)

    for ax, model, name in ((axes[0], vas, "Vasicek"), (axes[1], cir, "CIR")):
        sim = model.simulate(r0, T, steps, paths_n, seed=3)
        for i in range(n_show):
            ax.plot(t, sim[i] * 100, color=TEAL, lw=0.5, alpha=0.28)
        ax.plot(t, sim.mean(axis=0) * 100, color=INK, lw=2.0, label="Mean path")
        ax.axhline(model.theta * 100, color=OCHRE, ls="--", lw=1.3, label="θ")
        ax.axhline(0, color="#B03A2E", lw=1.0)

        neg = float((sim < 0).mean())
        ax.set_title(f"{name} — {neg:.1%} of simulated rates below zero",
                     fontsize=11, loc="left", color=INK)
        ax.set_xlabel("Years", fontsize=10)
        ax.set_ylabel("Short rate (%)", fontsize=10)
        ax.legend(fontsize=8.5, frameon=False)
        _style(ax)

    fig.text(0.01, 0.01, f"{paths_n:,} paths simulated, {n_show} shown | r0 = {r0:.1%}",
             fontsize=7.5, color=MUTED, family="monospace")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path
