# Option Pricing and Interest-Rate Risk

Black-Scholes with Greeks, Cox-Ross-Rubinstein binomial trees with early
exercise, variance-reduced Monte Carlo, and Vasicek and CIR short-rate models
with bond pricing and duration — implemented from first principles.

No pricing library is called anywhere. Every method is validated against a
closed form, a theoretical identity, or a convergence rate, and the test
suite is where those claims live.

---

## Two results worth the whole repository

**1. One price, three methods.**

| Method | European call | Error vs analytic |
|---|---|---|
| Black-Scholes, closed form | 10.450584 | — |
| Binomial, 5,000 steps | 10.450184 | −4.0e−04 |
| Monte Carlo, 500,000 paths | 10.434857 ± 0.007936 | inside the 95% interval |

Put-call parity holds to **exactly zero**. The binomial converges at order
`1/n` and Monte Carlo at order `1/√N`, both confirmed on a log-log plot with
reference slopes. Control variates cut Monte Carlo variance by a factor of
**6.9**.

**2. Duration is not a property of the bond.**

Under a one-factor mean-reverting model, sensitivity to the short rate is
capped by `B(T) = (1 − e^{−κT})/κ → 1/κ`. With κ = 0.3, no bond of any
maturity can have an effective duration above **3.33 years**.

| Maturity | Macaulay duration | Effective duration | Gap |
|---|---|---|---|
| 2y | 1.93 | 1.46 | −24% |
| 10y | 8.09 | 2.83 | −65% |
| 30y | 16.73 | 2.93 | **−82%** |

Quoting modified duration for a portfolio whose risk actually comes from
short-rate moves overstates the required hedge by a factor of five at the
long end. This is the single most useful thing in the repository and it falls
straight out of taking the model seriously rather than reaching for the
textbook formula.

Contract throughout: S = K = 100, T = 1 year, r = 5%, σ = 20%.
Bonds: 5% semi-annual coupon, face 100, r₀ = 3%.

---

## What is implemented

**Options** (`options.py`)
- Black-Scholes-Merton with dividend yield; delta, gamma, vega, theta, rho
  returned in reporting conventions (vega per vol point, theta per day)
- Implied volatility by Newton-Raphson with a bisection fallback for the
  low-vega wings, where Newton diverges
- Cox-Ross-Rubinstein binomial tree, European and American, returning the
  **early-exercise boundary** rather than only the price
- Monte Carlo with antithetic variates and a control variate on the terminal
  stock price, whose expectation is known exactly. The control coefficient is
  estimated on an **independent pilot sample**, since estimating it in-sample
  correlates it with the sample mean and biases the estimator

**Rates** (`rates.py`)
- Vasicek: closed-form affine bond prices, and **exact** simulation from the
  known Gaussian transition density — no discretisation error
- CIR: closed-form bond prices, Feller condition `2κθ > σ²` checked rather
  than assumed, full-truncation Euler simulation (naive Euler can step
  negative, where `√r` is undefined)
- Coupon bond pricing on the model's own curve
- Macaulay, modified, **effective** duration and convexity, with effective
  duration computed by repricing under a bumped short rate

---

## Validation

`pytest -q` — 38 tests.

- Benchmark call and put prices to 1e−9
- Put-call parity to machine precision across five spots and three vols
- Analytic Greeks against central differences
- Implied-vol round trip across vols from 8% to 120%
- Binomial error ratios confirmed in [1.7, 2.3] as steps double — order `1/n`
- American call **bit-identical** to European without dividends
- American put early-exercise premium 0.5167
- Analytic price inside the reported Monte Carlo 95% interval on at least
  16 of 20 seeds — this catches a wrong standard error, not just a wrong price
- Bond price → 1 as T → 0; monotone decreasing in T and in r₀
- CIR stays non-negative under Feller; Vasicek demonstrably does not, as
  designed
- Vasicek exact simulation reproduces the stationary mean and standard
  deviation `σ/√(2κ)`
- Effective duration bounded above by `1/κ` at every maturity
- Zero-coupon Macaulay duration equals maturity exactly

---

## Assumptions and limitations

- **Constant volatility.** Black-Scholes has no smile. Real option surfaces
  are not flat, so implied vol here is a quoting convention, not a forecast.
- **No dividends in the benchmark.** The American call result depends on
  this; with dividends, early exercise becomes optimal and the equality
  breaks.
- **The models are not calibrated to a market curve.** Parameters are chosen
  to be economically sensible and to illustrate the mechanics. Calibrating to
  observed swap or Treasury yields is the obvious next step and is not done
  here.
- **One factor.** Both models drive the entire curve from a single state
  variable, so they cannot produce a twist or a butterfly. That is precisely
  why effective duration caps at `1/κ` — the cap is an artefact of the model
  as much as a property of the bond, and a two-factor model would give a
  different answer.
- **Continuous compounding throughout**, so Macaulay and modified duration
  coincide. Under discrete compounding they differ by a factor of
  `1/(1 + y/m)`.

---

## Excel companion

`docs/quant_risk_model.xlsx` implements the same models as **live formulas** —
4,335 of them, no macros and no pasted results. Change an input on the
`Inputs` sheet and the Black-Scholes price, the 50-step binomial tree, both
yield curves and all four duration measures recalculate.

Six sheets: `Inputs`, `BlackScholes`, `Binomial` (three full 51x51 grids —
asset price, American put, European put), `RateModels`, `BondDuration`
(cash flows, a Newton-Raphson yield solve, and duration by repricing under a
bumped short rate), and `Validation`.

The `Validation` sheet checks all fourteen headline quantities against the
Python package **at matched settings** — the 50-step workbook tree is
compared against a 50-step Python tree, not a 5,000-step one, since comparing
across step counts would hide an implementation bug behind discretisation
error. Twelve rows agree to better than 1e-6; the tree rows agree to 1e-8.
The 50-step discretisation error against exact Black-Scholes is reported
separately as a documented property rather than folded into a loose
tolerance.

Rebuild it with `python docs/build_workbook.py`.

---

## Running it

```bash
pip install -r requirements.txt
python examples/run_analysis.py
pytest -q
```

Outputs land in `outputs/`: six figures, two CSVs and a JSON run summary.

---

## Repository layout

```
docs/
    quant_risk_report.pdf     methodology, results and validation
    quant_risk_model.xlsx     live-formula Excel implementation
    build_workbook.py         regenerates the workbook
    build_report.py           regenerates the PDF
src/quantrisk/
    options.py   Black-Scholes, Greeks, implied vol, binomial, Monte Carlo
    rates.py     Vasicek, CIR, bond pricing, duration and convexity
    plots.py     figures
examples/
    run_analysis.py
tests/
    test_quantrisk.py
```

## References

- Black, F. & Scholes, M. (1973). The pricing of options and corporate
  liabilities. *JPE* 81(3).
- Cox, J., Ross, S. & Rubinstein, M. (1979). Option pricing: a simplified
  approach. *JFE* 7(3).
- Vasicek, O. (1977). An equilibrium characterization of the term structure.
  *JFE* 5(2).
- Cox, J., Ingersoll, J. & Ross, J. (1985). A theory of the term structure of
  interest rates. *Econometrica* 53(2).
- Andersen, L. (2008). Simple and efficient simulation of the Heston model
  (full-truncation scheme).
- Glasserman, P. (2004). *Monte Carlo Methods in Financial Engineering*.

## Licence

MIT.
