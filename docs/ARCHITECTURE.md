# Architecture & Quantitative Design Notes

## 1. Multi-Agent Coordination Flow

Each simulated month `m` (from `0` to `24`) is orchestrated by `OrchestratorAgent`:

1. `MarketIntelligenceAgent.analyze_market(m)` loads the 12-month rolling synthetic return window, computes James-Stein shrinkage expected returns (`0.65 * prior + 0.35 * sample_mean`), regularizes the sample covariance matrix to guarantee positive semi-definiteness, and classifies the regime (`bullish`, `bearish`, `volatile`, `sideways`) and stress index (`[0.5, 10.0]`).
2. For each of the 50 clients (`CLI-001`..`CLI-050`) independently under per-client re-entrant locks (`ClientLockManager`):
   - `ClientProfilingAgent` verifies suitability bounds (`risk_score`, `max_volatility`, `min_cash_weight`, `restricted_assets`).
   - Monthly yield and scheduled deposits/withdrawals are applied via `apply_monthly_cashflow`, capping withdrawals at available cash so cash never turns negative.
   - `RiskManagementAgent` calculates portfolio volatility, HHI concentration, equity exposure, cash buffer, and drawdown from peak, issuing a `derisk_multiplier < 1.0` when limits are approached or breached.
   - `PortfolioMonitoringAgent` checks weight drift (`>= 5%`), withdrawal cash shortfalls, and risk alerts.
   - When triggered, `PortfolioAllocationAgent` executes `MPTOptimizer` (SciPy SLSQP) over eligible assets with box constraints, equity caps, volatility bounds, and sum-to-1 constraints—falling back to `COMPLIANT_SAFE_FALLBACK` on any solver failure.
   - `generate_rebalance_trades` emits sell-first then buy-second `ProposedTrade` orders accounting for 10 bps transaction costs.
   - Every proposed trade passes `ComplianceAgent` (centralized fail-closed `ComplianceValidator`) and writes an immutable `ComplianceAuditORM` row before `TradeExecutionAgent` atomically updates balances and records `TransactionORM`.

## 2. Synthetic Data Disclaimer

All market price paths and client profiles are synthetically generated using Cholesky-correlated log-normal factors and seeded random number generators (`numpy.random.default_rng`). They are intended strictly for deterministic simulation, optimization testing, and compliance verification, and do not represent real historical or future market performance.
