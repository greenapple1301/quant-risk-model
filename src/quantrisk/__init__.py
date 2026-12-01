"""Option pricing and interest-rate risk, implemented from first principles."""

from .options import (
    BinomialResult, BlackScholesResult, MonteCarloResult,
    binomial_tree, black_scholes, implied_volatility,
    monte_carlo_european, put_call_parity_gap,
)
from .rates import (
    CIR, BondRisk, Vasicek, bond_price_model, bond_risk,
    coupon_bond_cashflows, duration_sensitivity,
)

__version__ = "0.1.0"
__all__ = [
    "black_scholes", "BlackScholesResult", "implied_volatility",
    "binomial_tree", "BinomialResult",
    "monte_carlo_european", "MonteCarloResult", "put_call_parity_gap",
    "Vasicek", "CIR", "bond_risk", "BondRisk", "bond_price_model",
    "coupon_bond_cashflows", "duration_sensitivity",
]
