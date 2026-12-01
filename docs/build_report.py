"""Build the quantitative risk report PDF from the actual run outputs."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.platypus import PageBreak, Paragraph, Spacer  # noqa: E402

from report_builder import build, bullets, data_table, figure  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
S = json.loads((OUT / "run_summary.json").read_text())
zcb = pd.read_csv(OUT / "zcb_prices.csv")
dur = pd.read_csv(OUT / "duration.csv")

C = S["contract"]
EC = S["european_call"]
AM = S["american"]
RM = S["rate_models"]


def term_block(lines, s):
    """Shaded monospace block for shell commands."""
    from reportlab.lib import colors
    from reportlab.platypus import Table, TableStyle
    from reportlab.lib.units import mm
    txt = "<br/>".join(lines)
    para = Paragraph(txt, s["mono"])
    t = Table([[para]], colWidths=[168 * mm], hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F0F2EE")),
        ("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor("#D2D6CF")),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
    ]))
    return t


def story(s):
    st = []
    P = lambda t: Paragraph(t, s["body"])
    H1 = lambda t: Paragraph(t, s["h1"])
    H2 = lambda t: Paragraph(t, s["h2"])

    # ---------------- 1 ----------------
    st += [H1("1. Purpose and scope")]
    st += [P(
        "This document records the construction, validation and limitations of a "
        "set of derivative pricing and interest-rate risk models. Every method is "
        "implemented from the source papers; no pricing library is used. The "
        "document exists because a price without a validation record is an "
        "assertion, and because the assumptions behind these models are more "
        "interesting than the numbers they produce."
    )]
    st += [P(
        "<b>Two findings carry the report.</b> First, three independent pricing "
        "methods agree on the same European option to the precision each is "
        "theoretically capable of, which is what makes any of them trustworthy. "
        "Second, and more useful in practice, effective duration under a "
        "mean-reverting short-rate model is bounded above by the reciprocal of the "
        f"mean-reversion speed. With κ = {RM['vasicek']['kappa']}, a 30-year bond "
        f"has an effective duration of {dur[(dur.model=='Vasicek') & (dur.maturity==30)]['effective'].iloc[0]:.2f} "
        f"years against a Macaulay duration of {dur[(dur.model=='Vasicek') & (dur.maturity==30)]['macaulay'].iloc[0]:.2f}. "
        "Hedging that position on modified duration would size the hedge roughly "
        "five times too large."
    )]

    # ---------------- 2 ----------------
    st += [H1("2. Benchmark contract and parameters")]
    st += [data_table([
        ["Parameter", "Value"],
        ["Spot S", f"{C['S']:.0f}"],
        ["Strike K", f"{C['K']:.0f}"],
        ["Time to maturity T", f"{C['T']:.0f} year"],
        ["Risk-free rate r", f"{C['r']:.0%} continuously compounded"],
        ["Volatility σ", f"{C['sigma']:.0%}"],
        ["Dividend yield q", "0%"],
    ], col_widths=[62 * mm, 100 * mm])]
    st += [Spacer(1, 6)]
    st += [P(
        "No market data is required anywhere in this study; every figure is "
        "computed from these parameters, so the results are exactly reproducible."
    )]

    # ---------------- 3 ----------------
    st += [H1("3. Option pricing")]
    st += [H2("3.1 One price, three methods")]
    st += [P(
        "Black-Scholes is exact but European only. The binomial tree handles early "
        "exercise. Monte Carlo handles path dependence. Running all three on a "
        "contract where the answer is known is how the implementations are "
        "validated — agreement is the test, not redundancy."
    )]
    st += [data_table([
        ["Method", "Price", "Error vs analytic"],
        ["Black-Scholes, closed form", f"{EC['black_scholes']:.6f}", "—"],
        ["Binomial CRR, 5,000 steps", f"{EC['binomial_5000']:.6f}",
         f"{EC['binomial_5000'] - EC['black_scholes']:+.2e}"],
        ["Monte Carlo, 500,000 paths", f"{EC['monte_carlo_500k']:.6f}",
         f"± {EC['mc_std_error']:.6f} (1 s.e.)"],
    ], col_widths=[70 * mm, 46 * mm, 46 * mm])]
    st += [Spacer(1, 7)]
    st += [P(
        f"Put-call parity holds with a residual of {EC['put_call_parity_residual']:.1e} "
        "— exactly zero to machine precision, which is the sharpest available check "
        "on the sign conventions in the formulae. Antithetic and control variates "
        f"reduce Monte Carlo variance by a factor of {EC['variance_reduction']:.1f}. "
        "The control coefficient is estimated on an independent pilot sample: "
        "estimating it in-sample correlates it with the sample mean and introduces "
        "a small negative bias."
    )]
    st += figure(str(OUT / "01_convergence.png"),
                 "Figure 1. Convergence of both numerical methods against the "
                 "analytic price, with reference slopes. The binomial error falls "
                 "as 1/n and the Monte Carlo root-mean-square error as 1/√N, "
                 "matching theory in both cases.", s)

    st += [PageBreak()]

    st += [H2("3.2 Greeks")]
    g = S["greeks_call"]
    st += [data_table([
        ["Greek", "Value", "Convention"],
        ["Delta", f"{g['delta']:.6f}", "per unit of spot"],
        ["Gamma", f"{g['gamma']:.6f}", "per unit of spot squared"],
        ["Vega", f"{g['vega']:.6f}", "per 1 percentage point of volatility"],
        ["Theta", f"{g['theta']:.6f}", "per calendar day"],
        ["Rho", f"{g['rho']:.6f}", "per 1 percentage point of rate"],
    ], col_widths=[30 * mm, 42 * mm, 90 * mm])]
    st += [Spacer(1, 6)]
    st += [P(
        "Greeks are reported in the scaled units a risk report uses rather than as "
        "raw partial derivatives, because an unscaled vega of 37.5 invites being "
        "read as a loss of 37.5 for a one-point move in volatility when the correct "
        "figure is 0.375. All five are checked against central differences on the "
        "price in the test suite."
    )]
    st += figure(str(OUT / "02_greeks.png"),
                 "Figure 2. Delta and gamma against spot at three maturities. As "
                 "maturity shortens, delta approaches a step function at the strike "
                 "and gamma concentrates there — which is why short-dated "
                 "at-the-money positions are difficult to hedge.", s)

    st += [H2("3.3 Early exercise")]
    st += [P(
        f"The American put is worth {AM['put']:.6f} against {AM['european_put']:.6f} "
        f"for the European, an early-exercise premium of "
        f"{AM['early_exercise_premium']:.6f}. The American call, on a "
        "non-dividend-paying stock, prices bit-identically to the European at the "
        "same step count — the textbook result that early exercise of such a call "
        "is never optimal. That equality is asserted in the test suite as an "
        "exact comparison, since any deviation would indicate an error in the "
        "exercise logic rather than a numerical artefact."
    )]
    st += figure(str(OUT / "03_exercise_boundary.png"),
                 "Figure 3. The early-exercise boundary for the American put: the "
                 "critical spot below which immediate exercise beats continuation. "
                 "The boundary rises toward the strike as maturity approaches. This "
                 "is the economically useful output, and it is why a tree is worth "
                 "running rather than an approximation formula.", s)

    st += [PageBreak()]

    # ---------------- 4 ----------------
    st += [H1("4. Interest-rate models")]
    v, c = RM["vasicek"], RM["cir"]
    st += [P(
        "Two one-factor affine models are implemented, so zero-coupon bond prices "
        "have closed form in both. The difference between them is the reason both "
        "are here. Vasicek is Gaussian: tractable, exactly simulable, and it permits "
        "negative rates. CIR scales diffusion by the square root of the rate, so "
        "rates stay non-negative provided the Feller condition holds."
    )]
    st += [data_table([
        ["Model", "κ", "θ", "σ", "Feller 2κθ > σ²"],
        ["Vasicek", f"{v['kappa']}", f"{v['theta']:.1%}", f"{v['sigma']:.1%}",
         "not applicable"],
        ["CIR", f"{c['kappa']}", f"{c['theta']:.1%}", f"{c['sigma']:.1%}",
         f"{2 * c['kappa'] * c['theta']:.4f} > {c['sigma'] ** 2:.4f} — satisfied"],
    ], col_widths=[26 * mm, 18 * mm, 20 * mm, 20 * mm, 78 * mm], font_size=8)]
    st += [Spacer(1, 6)]
    st += [P(
        "The Feller condition is checked in code rather than assumed. Vasicek is "
        "simulated exactly from its known Gaussian transition density, so it carries "
        "no discretisation error; CIR uses a full-truncation Euler scheme, because a "
        "naive Euler step can move the rate below zero where the square root is "
        "undefined."
    )]

    st += figure(str(OUT / "04_yield_curves.png"),
                 "Figure 4. Model-implied spot curves from three starting short "
                 "rates. Both models pull the curve toward θ, producing upward-"
                 "sloping curves from below and inverted curves from above — mean "
                 "reversion generating curve shape from a single state variable.", s)

    st += figure(str(OUT / "05_rate_paths.png"),
                 "Figure 5. Simulated short-rate paths. The Vasicek panel shows the "
                 "model's defining weakness: a non-trivial share of simulated rates "
                 "fall below zero. CIR does not, by construction. Neither is 'more "
                 "correct' — negative rates have been observed in practice — but "
                 "the choice must be made deliberately.", s)

    st += [H2("4.1 Zero-coupon prices and spot yields")]
    zrows = [["Maturity", "Vasicek P(0,T)", "Vasicek yield", "CIR P(0,T)", "CIR yield"]]
    for _, r in zcb.iterrows():
        zrows.append([f"{r['maturity']:.0f}y", f"{r['vasicek_zcb']:.6f}",
                      f"{r['vasicek_yield']:.4%}", f"{r['cir_zcb']:.6f}",
                      f"{r['cir_yield']:.4%}"])
    st += [data_table(zrows, col_widths=[26 * mm] + [34 * mm] * 4, font_size=8)]

    st += [PageBreak()]

    # ---------------- 5 ----------------
    st += [H1("5. Duration and the cost of the wrong measure")]
    st += [P(
        "Duration is routinely treated as a property of the bond. Under a short-rate "
        "model it is a property of the bond <i>and</i> the assumed rate dynamics. "
        "Two measures are computed. Macaulay and modified duration use the bond's "
        "own yield and assume a parallel shift of a flat curve. Effective duration "
        "reprices the bond under the model with the short rate bumped up and down."
    )]
    st += [P(
        "They disagree substantially, and the disagreement is systematic rather than "
        "numerical. A bump to the short rate does not shift the model curve in "
        "parallel: mean reversion damps the effect at the long end, since the "
        "sensitivity of a T-maturity discount factor is B(T) = (1 − e<super>−κT</super>)/κ, "
        "which is bounded above by 1/κ. No bond of any maturity can therefore have "
        f"an effective duration above {1 / v['kappa']:.2f} years under these dynamics."
    )]
    drows = [["Model", "Maturity", "Price", "YTM", "Macaulay", "Effective", "Gap"]]
    for _, r in dur.iterrows():
        drows.append([r["model"], f"{r['maturity']:.0f}y", f"{r['price']:.2f}",
                      f"{r['ytm']:.2%}", f"{r['macaulay']:.3f}",
                      f"{r['effective']:.3f}", f"{r['gap_pct']:+.1f}%"])
    st += [data_table(drows, col_widths=[24 * mm, 22 * mm, 24 * mm, 22 * mm,
                                         24 * mm, 24 * mm, 22 * mm], font_size=7.6)]
    st += [Spacer(1, 8)]
    st += figure(str(OUT / "06_duration.png"),
                 "Figure 6. Left: modified against effective duration across "
                 "maturities for both models. Right: effective duration as the "
                 "mean-reversion speed varies, holding the bond fixed — the same "
                 "bond has materially different interest-rate risk under different "
                 "assumed dynamics.", s)
    st += [P(
        "<b>Practical consequence.</b> A liability portfolio with long-dated cash "
        "flows, hedged on modified duration against an instrument whose risk is "
        "genuinely driven by the short rate, will be over-hedged by a wide margin. "
        "The correct measure depends on which risk is actually being hedged, and "
        "that question is answered by the model, not by the cash flows alone."
    )]

    st += [PageBreak()]

    # ---------------- 6 ----------------
    st += [H1("6. Validation")]
    st += [P(
        "Thirty-eight automated tests accompany the code. Each method is pinned to a "
        "closed form, a theoretical identity, or a convergence rate."
    )]
    st += bullets([
        "Benchmark call and put prices reproduced to 1e−9.",
        "Put-call parity to machine precision across five spot levels and three "
        "volatilities.",
        "Analytic Greeks agree with central differences on the price.",
        "Implied volatility round-trips across volatilities from 8% to 120%, "
        "including the low-vega wings where Newton-Raphson diverges and the "
        "bisection fallback takes over.",
        "Binomial error ratios fall in [1.7, 2.3] as steps double, confirming order "
        "1/n convergence.",
        "American call is bit-identical to European without dividends.",
        "The analytic price falls inside the reported Monte Carlo 95% interval on "
        "at least 16 of 20 seeds. This tests the standard error, not merely the "
        "price — an estimator can be accurate and still report a wrong interval.",
        "Bond prices tend to par as T → 0 and decrease monotonically in both "
        "maturity and short rate.",
        "CIR remains non-negative under Feller; Vasicek demonstrably does not, as "
        "designed.",
        "Vasicek exact simulation reproduces the stationary mean θ and standard "
        "deviation σ/√(2κ).",
        "Effective duration is bounded above by 1/κ at every maturity tested.",
        "Zero-coupon Macaulay duration equals maturity exactly.",
    ], s)

    st += [H2("6.1 Reproducing this analysis")]
    st += [P(
        "No market data is required, so every number in this document is reproducible from "
        "the stated parameters alone on any machine."
    )]
    st += [term_block([
        "git clone https://github.com/YOUR-USERNAME/quant-risk-toolkit",
        "cd quant-risk-toolkit",
        "pip install -r requirements.txt",
        "python examples/run_analysis.py&nbsp;&nbsp;&nbsp;# regenerates every figure and CSV",
        "pytest -q&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;# 38 passed",
        "python docs/build_workbook.py&nbsp;&nbsp;# rebuilds the Excel model",
        "python docs/build_report.py&nbsp;&nbsp;&nbsp;&nbsp;# rebuilds this PDF",
    ], s)]
    st += [Spacer(1, 9)]
    st += [P(
        "The Excel companion workbook implements the same models as live formulas and is "
        "checked against this package on the Validation sheet at matched settings - the "
        "50-step workbook tree against a 50-step Python tree, not a 5,000-step one, since "
        "comparing across step counts would hide an implementation error behind "
        "discretisation error."
    )]
    st += [Spacer(1, 5)]
    st += [data_table([
        ["Check", "Tolerance"],
        ["Benchmark call and put prices", "1e-9"],
        ["Put-call parity, 5 spots x 3 volatilities", "machine precision"],
        ["Analytic Greeks vs. central differences", "1e-6"],
        ["Implied volatility round trip, 8% to 120%", "1e-6"],
        ["Binomial convergence order as steps double", "error ratio in [1.7, 2.3]"],
        ["American call equals European, no dividends", "exact"],
        ["Analytic price inside Monte Carlo 95% interval", "at least 16 of 20 seeds"],
        ["Bond price to par as T tends to 0", "1e-8"],
        ["CIR non-negative under the Feller condition", "below 0.1% of draws"],
        ["Vasicek exact simulation stationary moments", "2e-3 mean, 10% s.d."],
        ["Effective duration below 1/kappa at every maturity", "strict"],
        ["Zero-coupon Macaulay duration equals maturity", "1e-9"],
        ["Excel workbook vs. Python, matched settings", "1e-8"],
    ], col_widths=[112 * mm, 50 * mm], font_size=8)]

    st += [PageBreak()]

    # ---------------- 7 ----------------
    st += [H1("7. Limitations")]
    st += bullets([
        "<b>Constant volatility.</b> Black-Scholes has no smile. Implied volatility "
        "here is a quoting convention, not a forecast, and the model will "
        "misprice wings against any real surface.",
        "<b>No dividends in the benchmark.</b> The American call equality depends "
        "on this; with dividends, early exercise can become optimal and the result "
        "breaks.",
        "<b>The rate models are not calibrated to a market curve.</b> Parameters "
        "are chosen to be economically sensible and to illustrate the mechanics. "
        "Calibration to observed Treasury or swap yields is the natural next step "
        "and is not attempted here.",
        "<b>One factor.</b> Both models drive the whole curve from a single state "
        "variable, so neither can produce a twist or a butterfly. The 1/κ cap on "
        "effective duration is as much an artefact of that restriction as a "
        "property of the bond; a two-factor model would give a different answer, "
        "and a reader should treat the specific magnitudes accordingly.",
        "<b>Continuous compounding throughout</b>, so Macaulay and modified "
        "duration coincide. Under discrete compounding they differ by a factor of "
        "1/(1 + y/m).",
        "<b>No credit risk, liquidity or transaction costs</b> anywhere in the "
        "study.",
    ], s)

    st += [H1("8. References")]
    for ref in [
        "Black, F. and Scholes, M. (1973). The pricing of options and corporate "
        "liabilities. Journal of Political Economy 81(3), 637-654.",
        "Cox, J., Ross, S. and Rubinstein, M. (1979). Option pricing: a simplified "
        "approach. Journal of Financial Economics 7(3), 229-263.",
        "Vasicek, O. (1977). An equilibrium characterization of the term structure. "
        "Journal of Financial Economics 5(2), 177-188.",
        "Cox, J., Ingersoll, J. and Ross, S. (1985). A theory of the term structure "
        "of interest rates. Econometrica 53(2), 385-407.",
        "Glasserman, P. (2004). Monte Carlo Methods in Financial Engineering. "
        "Springer.",
        "Hull, J. (2018). Options, Futures and Other Derivatives, 10th edition.",
    ]:
        st += [Paragraph(ref, s["body"])]
    return st


path = str(ROOT / "docs" / "quant_risk_report.pdf")
build(
    path,
    "Option Pricing and Interest-Rate Risk",
    "Black-Scholes, binomial trees and Monte Carlo; Vasicek and CIR short-rate "
    "models with bond pricing and duration.<br/>Methodology, results and validation. "
    "Personal technical study.",
    "Option Pricing and Interest-Rate Risk — Methodology and Validation",
    "All results reproducible from the stated parameters; no market data required",
    story,
)
print("wrote", path)
