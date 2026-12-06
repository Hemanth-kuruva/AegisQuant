# Autonomous Portfolio Management System (AegisQuant)

**VIT × Yubi Engineering Campus Challenge — Problem 5**  
**Candidate:** Kuruva Hemanth Kumar | **Institution:** VIT-AP University | **Roll Number:** 23BCE9578

## Project Overview & Problem Statement

AegisQuant is a full-stack, multi-agent autonomous wealth management platform engineered to continuously manage **50 distinct client accounts** across a **24-month multi-regime market horizon** with **zero compliance breaches or unsuitable trades**.

Every investment decision flows through an 8-agent pipeline backed by Modern Portfolio Theory (SciPy SLSQP optimization with a compliance-safe fallback), fail-closed centralized compliance validation, per-client re-entrant locking, SQLite/PostgreSQL ACID persistence, and an institutional React analytics console.

## Key Features

- **50 Independent Client Mandates (`CLI-001`..`CLI-050`)**: Distinct conservative, moderate, and aggressive risk profiles, capital sizes, horizons, liquidity needs, monthly cashflows, ESG-only flags, and per-client restricted asset lists.
- **8 Real Autonomous Agents**:
  1. `ClientProfilingAgent` — Suitability validation, risk scoring, liquidity floor enforcement.
  2. `MarketIntelligenceAgent` — Rolling shrinkage returns, regularized PSD covariance, regime & stress detection.
  3. `PortfolioAllocationAgent` — Constrained MPT optimization (SciPy SLSQP) + deterministic safe fallback.
  4. `RiskManagementAgent` — Real-time portfolio volatility, HHI concentration, drawdown monitoring & de-risking triggers.
  5. `ComplianceAgent` — Fail-closed centralized gatekeeper auditing every approved and rejected order.
  6. `TradeExecutionAgent` — Per-client locked atomic execution; blocks duplicate orders, negative cash, and oversells.
  7. `PortfolioMonitoringAgent` — Drift threshold (`5%`), liquidity shortfall, and risk-trigger detection.
  8. `OrchestratorAgent` — Deterministic coordination, retry handling, and mandatory compliance gating.
- **24-Month Multi-Asset Synthetic Simulator**: Supports `equities`, `bonds`, `etfs`, and `cash` (14 instruments) across `bullish`, `bearish`, `volatile`, `sideways`, and `mixed` market regimes with configurable random seeds and 10 bps transaction costs. *(Synthetic data does not represent real market performance.)*
- **Institutional React Dashboard**: Live KPIs, 50-client search/inspector, risk-return dispersion scatter & Sharpe analytics, 8-agent pipeline monitor, interactive Compliance Gate Tester, simulation lifecycle controls (start/pause/resume/reset), and full transaction ledger.

## Architecture Diagram

```
+-------------------------------------------------------------------+
|               React + Tailwind + Recharts Frontend                |
|  Dashboard | Clients | Analytics | Agents | Compliance | Sim/Tx   |
+---------------------------------+---------------------------------+
                                  | REST / JSON (/api/*)
+---------------------------------v---------------------------------+
|                     FastAPI Backend (src/main.py)                 |
|  SimulationService  <--->  PortfolioService  <--->  ClientLocks   |
+---------------------------------+---------------------------------+
                                  |
+---------------------------------v---------------------------------+
|                 OrchestratorAgent (src/agents/)                   |
|  1. MarketIntelligenceAgent  ->  2. ClientProfilingAgent          |
|  3. RiskManagementAgent      ->  4. PortfolioMonitoringAgent      |
|  5. PortfolioAllocationAgent (SciPy MPT + Safe Fallback)          |
|  6. ComplianceAgent (Fail-Closed Validator -> 14+ Invariants)     |
|  7. TradeExecutionAgent (Atomic DB Update + Idempotency Guard)    |
+---------------------------------+---------------------------------+
                                  | SQLAlchemy 2.0 (ACID)
+---------------------------------v---------------------------------+
|        SQLite (WAL Mode, Default) / PostgreSQL (Configurable)     |
+-------------------------------------------------------------------+
```

## Non-Negotiable Compliance Invariants (Fail-Closed)

1. Valid isolated `client_id` required for every trade.
2. Client suitability & risk-tier validation enforced on every order.
3. Mandatory `ComplianceResult.approved == True` before execution.
4. Restricted and non-ESG-compliant assets blocked from purchase.
5. Client-specific `max_single_asset_weight`, `max_equity_weight`, `min_cash_weight`, and `max_volatility` limits enforced.
6. Portfolio weights sum to `1.0` within `1e-4` numerical tolerance.
7. Negative cash balances strictly prevented.
8. Selling more units than owned strictly prevented.
9. Duplicate `order_id` execution prevented at validator, lock, and DB unique-index layers.
10. Cross-client asset transfers prohibited; strict client isolation.
11. Immutable `ComplianceAuditORM` record written for both approved and rejected trades.
12. Failed/rejected transactions never modify cash or holdings.
13. Rebalancing orders traverse the identical compliance gate.
14. Per-client `RLock` concurrency control prevents race-condition double allocation.
15. Fail-closed exception handling rejects any order if compliance evaluation errors.

## Technology Stack

- **Backend:** Python 3.12, FastAPI 0.115.6, Pydantic 2.10.4, SQLAlchemy 2.0.36, SQLite (WAL) / PostgreSQL-ready
- **Quantitative Engine:** NumPy 2.2.1, Pandas 2.2.3, SciPy 1.15.0 (SLSQP)
- **Frontend:** React 18.3.1, Vite 6, Tailwind CSS 3.4, Recharts 2.15, Lucide Icons
- **Testing & Benchmarking:** Pytest 8.3.4, HTTPX 0.28.1, psutil 6.1.1

## Folder Structure

```
yubi-challenge/
|-- README.md
|-- SUBMISSION.md
|-- Dockerfile
|-- Dockerfile.frontend
|-- docker-compose.yml
|-- requirements.txt
|-- .env.example
|-- .gitignore
|-- src/
|   |-- main.py
|   |-- api/
|   |-- agents/
|   |-- core/
|   |-- models/
|   |-- services/
|   |-- simulation/
|   |-- portfolio/
|   |-- compliance/
|   |-- database/
|   |-- analytics/
|   |-- utils/
|-- frontend/
|-- tests/ (unit, integration, invariants, stress)
|-- data/
|-- scripts/
|-- benchmarks/
|-- reports/
|-- docs/
```

## Installation & Execution

### One-Command Docker Execution

```bash
docker compose up --build
```

This builds both containers, executes `scripts/run_evaluation.py` (verifying 50 clients × 24 months with 0 compliance breaches), starts the FastAPI backend, and serves the React UI.

- **Frontend URL:** `http://localhost:5173`
- **Backend API URL:** `http://localhost:8000` (Swagger Docs: `http://localhost:8000/docs`)

### Local Development Setup

**Backend:**
```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts/run_evaluation.py
uvicorn src.main:app --host 0.0.0.0 --port 8000
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```

## Running Tests & Benchmarks

```bash
# Run complete automated test suite (unit, invariants, stress, integration)
python -m pytest -v

# Run repeatable 50-client x 24-month benchmark
python benchmarks/run_benchmark.py
```

## Measured Sample Simulation & Benchmark Results

Generated from `benchmarks/run_benchmark.py` (`seed=42`, `market_regime=mixed`, `50` clients, `24` months, Windows 11 / Python 3.12.1 / 16 CPUs):

- **Total Wall Time:** `31.99s` (well under the 180s / 3-minute requirement)
- **Transactions Evaluated:** `6,413` (`6,413` executed, `0` compliance breaches)
- **Mean / p95 Compliance Latency:** `0.37 ms` / `0.50 ms`
- **Mean Trade Execution Latency:** `1.44 ms`
- **Initial AUM -> Ending AUM:** `$59,850,000` -> `$96,720,638.59` (`+61.61%`)
- **Average Sharpe Ratio / Max Drawdown:** `1.842` / `4.09%` (`5.69%` worst client drawdown)

## Troubleshooting

- **Backend unreachable in frontend:** Confirm `uvicorn src.main:app --port 8000` is running and `VITE_API_PROXY_TARGET` matches.
- **Database reset:** Delete `data/portfolio_system.db` or click **Reset** in Simulation Control.
- **Windows TestClient asyncio socket issue in restricted sandboxes:** FastAPI `TestClient` uses `socket.socketpair()` internally; run integration tests in a standard local environment with loopback sockets permitted.
