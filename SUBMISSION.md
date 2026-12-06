Submission Header: Problem Number 5 & Autonomous Portfolio Management System

Candidate Name: Kuruva Hemanth Kumar

Institution & Roll Identifier: VIT-AP University | 23BCE9578

GitHub Repository Link: https://github.com/Hemanth-kuruva/AegisQuant

Target Commit Hash: 63d22bb25a63c4d8f93c3cfca0de7d1596e444b8

## 1. Problem Definition

Autonomous wealth platforms must manage heterogeneous client portfolios continuously across shifting market regimes without violating client suitability mandates, asset restrictions, or balance invariants. The objective is to engineer a multi-agent system managing 50 independent client accounts over a 24-month synthetic horizon with zero executed compliance breaches, full auditability, and execution under three minutes.

## 2. Solution Approach with use case

The system models an institutional wealth-management desk serving 50 clients (`CLI-001` through `CLI-050`) spanning conservative retirees seeking capital preservation, moderate growth savers, and aggressive long-horizon investors, including ESG-mandated accounts. Each simulated month, an Orchestrator coordinates seven specialist agents: Market Intelligence estimates rolling shrinkage returns and covariance; Client Profiling validates investor constraints; Risk Management monitors volatility, Herfindahl concentration, and peak-to-trough drawdown; Portfolio Monitoring detects allocation drift (`>= 5%`) or cash shortfalls; Portfolio Allocation runs constrained Modern Portfolio Theory optimization (SciPy SLSQP) with a deterministic safe fallback; Compliance validates every proposed trade fail-closed; and Trade Execution settles approved orders atomically.

## 3. User Interface Design

Built in React 18, Tailwind CSS, and Recharts (`frontend/`), the dark-themed institutional dashboard presents seven operational views: Executive Dashboard (total AUM, returns, compliance status, aggregate class mix, 24-month trajectory), Client Accounts (search/filter 50 clients plus per-client holdings and return drawer), Portfolio Analytics (50-client risk-return scatter, Sharpe leaderboard, cohort metrics), Agent Monitoring (8-agent pipeline and live decision/rejection feed), Compliance Center (immutable audit ledger and interactive order gate tester), Simulation Control (seed, regime, start/pause/resume/reset), and Transaction History.

## 4. System Architecture & Technical Approach

The FastAPI backend (`src/main.py`) exposes REST endpoints backed by SQLAlchemy 2.0 ORM persistence (`SQLite` in WAL mode by default, `PostgreSQL`-compatible via `DATABASE_URL`). Market simulation (`src/simulation/market_data.py`) generates reproducible Cholesky-correlated synthetic returns across 14 instruments in four asset classes (`equities`, `bonds`, `etfs`, `cash`) under `bullish`, `bearish`, `volatile`, `sideways`, and `mixed` regimes. Optimization (`src/portfolio/optimizer.py`) solves mean-variance utility subject to restricted-asset exclusions, single-asset caps, equity caps, volatility limits, minimum cash buffers, and unit-sum weights, switching automatically to `COMPLIANT_SAFE_FALLBACK` if SLSQP fails to converge.

## 5. Invariants, Concurrency & Edge Conditions

A centralized fail-closed `ComplianceValidator` (`src/compliance/validator.py`) enforces 15 invariants before any balance mutation: valid client ID, suitability/ESG matching, mandatory compliance approval, restricted-asset blocks, post-trade volatility/concentration/equity/cash checks, weight-sum tolerance (`1e-4`), non-negative cash, holdings sufficiency, duplicate `order_id` rejection (in memory, validator, and DB unique constraint), strict client isolation, immutable audit records on rejections, and automatic rejection on validator exceptions. Per-client `RLock` (`ClientLockManager`) serializes concurrent trades per account without blocking unrelated clients. Withdrawals exceeding cash cap safely and trigger liquidity-raising rebalances.

## 6. Empirical Benchmarks & Performance Metrics

Measured locally on Windows 11 (Python 3.12.1, 16 CPUs) via `benchmarks/run_benchmark.py` (`seed=42`, `mixed` regime, 50 clients, 24 months):
- **Total Wall Time:** `31.99s` (simulation loop `30.67s`; within 180s limit).
- **Throughput & Latency:** `6,413` trades evaluated and executed; mean compliance latency `0.37 ms` (`p95: 0.50 ms`); mean execution latency `1.44 ms`.
- **Memory & Compliance:** Process RSS `128.39 MB` to `135.75 MB`; `0` executed compliance breaches.
- **Portfolio Outcomes:** Initial AUM `$59.85M` to `$96.72M` (`+61.61%` on synthetic `seed=42` path); average Sharpe `1.842`; average max drawdown `4.09%` (worst `5.69%`).
- **Automated Tests:** All `21` pytest tests (unit, invariants, stress/concurrency, integration) pass; `vite build` succeeds.
- **Pending Verification:** Full `docker compose up --build` container execution remains unverified locally because Docker is not installed on the development machine.

## 7. Trade-Off Analysis & Scalability Limits

Using SQLite WAL with per-client `RLock` enables zero-setup reproducibility and fast single-node execution (~32s for 50×24), but scales vertically within one process; scaling to thousands of concurrent accounts requires switching `DATABASE_URL` to PostgreSQL with row-level `SELECT FOR UPDATE` locks and distributed task workers. Shrinkage mean-variance optimization stabilizes weights compared to raw sample means, though synthetic log-normal regimes remain stylized approximations rather than real market dynamics.

## 8. AI Assistance Audit Log

- **Tools Used:** Google Antigravity AI coding assistant for architecture scaffolding, module implementation, test authoring, and debugging.
- **Diagnosed & Fixed Error 1:** `TransactionORM.client_id` initially declared a SQLite `ForeignKey("clients.client_id")`, which would raise an `IntegrityError` when auditing rejected orders for nonexistent client IDs; fixed by removing the FK constraint on `TransactionORM.client_id` while retaining an index.
- **Diagnosed & Fixed Error 2:** Pytest fixture isolation initially left the global `_simulation_service` singleton holding stale state across `TestClient` lifespans; fixed by resetting `_simulation_service` in `tests/conftest.py`.
