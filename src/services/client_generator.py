"""Deterministic synthetic 50-client generator across Conservative, Moderate, and Aggressive profiles."""

from typing import List
import numpy as np

from src.models.domain import ClientProfile
from src.models.enums import LiquidityNeed, RiskCategory


FIRST_NAMES = [
    "Aarav", "Ananya", "Vivaan", "Diya", "Aditya", "Ishita", "Rohan", "Kavya", "Arjun", "Meera",
    "Siddharth", "Neha", "Karthik", "Priya", "Vikram", "Sneha", "Nikhil", "Pooja", "Rahul", "Shreya",
    "Elena", "Marcus", "Clara", "Liam", "Sophia", "Noah", "Maya", "Ethan", "Zara", "Lucas",
    "Hannah", "Daniel", "Aria", "Samuel", "Nadia", "Oliver", "Leah", "Gabriel", "Tessa", "Julian",
    "Surya", "Tanvi", "Pranav", "Riya", "Varun", "Aditi", "Dev", "Nandini", "Harsh", "Kiran",
]

LAST_NAMES = [
    "Sharma", "Patel", "Reddy", "Nair", "Iyer", "Verma", "Kapoor", "Menon", "Rao", "Gupta",
    "Kulkarni", "Joshi", "Malhotra", "Mehta", "Desai", "Bhat", "Chatterjee", "Sen", "Pillai", "Kaur",
    "Vance", "Sterling", "Mercer", "Hayes", "Brooks", "Bennett", "Foster", "Morgan", "Reed", "Cole",
    "Chen", "Lin", "Park", "Tanaka", "Sato", "Muller", "Weber", "Laurent", "Rossi", "Silva",
    "Bose", "Das", "Kulkarni", "Mishra", "Sinha", "Tiwari", "Agarwal", "Khanna", "Bansal", "Chopra",
]


def generate_synthetic_clients(count: int = 50, seed: int = 42) -> List[ClientProfile]:
    """Generate `count` distinct, reproducible investor profiles with varied constraints."""
    rng = np.random.default_rng(seed)
    clients: List[ClientProfile] = []

    for idx in range(count):
        client_id = f"CLI-{idx + 1:03d}"
        name = f"{FIRST_NAMES[idx % len(FIRST_NAMES)]} {LAST_NAMES[(idx * 7 + 3) % len(LAST_NAMES)]}"

        # Balanced distribution: ~32% conservative, ~36% moderate, ~32% aggressive
        mod = idx % 3
        if mod == 0:
            risk_cat = RiskCategory.CONSERVATIVE
            age = int(rng.integers(52, 76))
            horizon = int(rng.integers(2, 8))
            risk_score = int(rng.integers(15, 38))
            objective = str(rng.choice(["Capital Preservation", "Retirement Income", "Inflation Protection"]))
            liquidity = LiquidityNeed.HIGH if idx % 2 == 0 else LiquidityNeed.MEDIUM
            max_vol = float(np.round(rng.uniform(0.065, 0.095), 3))
            max_dd = float(np.round(rng.uniform(0.07, 0.11), 3))
            max_single = float(np.round(rng.uniform(0.22, 0.28), 2))
            max_eq = float(np.round(rng.uniform(0.25, 0.40), 2))
            min_cash = 0.14 if liquidity == LiquidityNeed.HIGH else 0.08
            restricted = ["EQ_EMERGING", "BD_HIGH_YIELD"]
            if idx % 6 == 0:
                restricted.append("EQ_US_TECH")
            monthly_cf = float(np.round(rng.uniform(-1200.0, 800.0), 2))
        elif mod == 1:
            risk_cat = RiskCategory.MODERATE
            age = int(rng.integers(34, 56))
            horizon = int(rng.integers(6, 16))
            risk_score = int(rng.integers(42, 68))
            objective = str(rng.choice(["Balanced Growth", "Education Funding", "Tax-Efficient Accumulation"]))
            liquidity = LiquidityNeed.MEDIUM if idx % 4 != 0 else LiquidityNeed.LOW
            max_vol = float(np.round(rng.uniform(0.115, 0.155), 3))
            max_dd = float(np.round(rng.uniform(0.14, 0.20), 3))
            max_single = float(np.round(rng.uniform(0.25, 0.32), 2))
            max_eq = float(np.round(rng.uniform(0.55, 0.70), 2))
            min_cash = 0.07 if liquidity == LiquidityNeed.MEDIUM else 0.04
            restricted = ["BD_HIGH_YIELD"] if idx % 2 == 0 else []
            monthly_cf = float(np.round(rng.uniform(500.0, 3500.0), 2))
        else:
            risk_cat = RiskCategory.AGGRESSIVE
            age = int(rng.integers(23, 42))
            horizon = int(rng.integers(12, 32))
            risk_score = int(rng.integers(72, 95))
            objective = str(rng.choice(["Aggressive Wealth Growth", "Long-Term Alpha", "Capital Appreciation"]))
            liquidity = LiquidityNeed.LOW if idx % 5 != 0 else LiquidityNeed.MEDIUM
            max_vol = float(np.round(rng.uniform(0.185, 0.255), 3))
            max_dd = float(np.round(rng.uniform(0.24, 0.34), 3))
            max_single = float(np.round(rng.uniform(0.30, 0.38), 2))
            max_eq = float(np.round(rng.uniform(0.78, 0.92), 2))
            min_cash = 0.03 if liquidity == LiquidityNeed.LOW else 0.06
            restricted = []
            if idx % 5 == 2:
                restricted.append("ETF_REIT")
            monthly_cf = float(np.round(rng.uniform(1000.0, 5000.0), 2))

        esg_only = (idx % 4 == 1)
        if esg_only and "EQ_ENERGY" not in restricted:
            restricted.append("EQ_ENERGY")

        initial_capital = float(np.round(rng.uniform(80_000.0, 2_200_000.0), -3))

        clients.append(
            ClientProfile(
                client_id=client_id,
                name=name,
                age=age,
                financial_objective=objective,
                risk_category=risk_cat,
                risk_score=risk_score,
                investment_horizon_years=horizon,
                initial_capital=initial_capital,
                liquidity_needs=liquidity,
                monthly_cashflow=monthly_cf,
                restricted_assets=sorted(set(restricted)),
                esg_only=esg_only,
                max_volatility=max_vol,
                max_drawdown_limit=max_dd,
                max_single_asset_weight=max_single,
                max_equity_weight=max_eq,
                min_cash_weight=min_cash,
            )
        )

    return clients
