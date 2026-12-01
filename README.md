# Option Pricing and Interest-Rate Risk

Black-Scholes with Greeks, Cox-Ross-Rubinstein binomial trees with early exercise, variance-reduced Monte Carlo, and Vasicek and CIR short-rate models with bond pricing and duration — implemented from first principles, with no pricing library called.

## What it does

Prices European and American options three ways and checks they agree, and prices bonds under one-factor short-rate models.

Headline: Black-Scholes, a 5,000-step binomial tree and Monte Carlo all give a European call price of about $10.45 (S = K = 100, T = 1 year, r = 5%, sigma = 20%). Effective duration under a mean-reverting short-rate model is capped at 1/kappa — 3.33 years when kappa = 0.3 — however long the bond.

## Method

Black-Scholes-Merton with dividend yield and Greeks, implied volatility by Newton-Raphson with a bisection fallback, CRR binomial trees returning the early-exercise boundary, Monte Carlo with antithetic and control variates, and Vasicek / CIR with closed-form bond prices, effective duration and convexity.

## How to run it

```bash
pip install -r requirements.txt
python examples/run_analysis.py
pytest -q
```

## Full write-up

[quant_risk_report.pdf](docs/quant_risk_report.pdf) — methodology, results and validation. [quant_risk_model.xlsx](docs/quant_risk_model.xlsx) is the same models as live Excel formulas.
