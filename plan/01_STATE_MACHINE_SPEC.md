# 01_STATE_MACHINE_SPEC.md: The 4 Phases of Capital & Strategy Enforcement

This specification defines the deterministic State Machine. The Harness uses this to dictate NOT ONLY the risk, but WHICH strategies the LLM is allowed to use.

## Global Variables
- `INITIAL_DEPOSIT`: Float (e.g., R$ 10,000)
- `CURRENT_EQUITY`: Float (Fetched via MT5 MCP)
- `TOTAL_WITHDRAWN`: Float
- `LLM_COSTS_MONTH` & `VPS_COSTS_MONTH`: Float
- `TAX_RATE`: Float (0.20)

## Phase 0: Principal Recovery (Rule 1)
**Condition**: `TOTAL_WITHDRAWN < INITIAL_DEPOSIT`
**Objective**: Return the initial deposit with near-zero market risk.
**Harness Constraints**:
- **Allowed Strategy**: ONLY `Statistical Arbitrage (Pairs Trading)`.
- **Enforcement**: The Harness will REJECT any single-leg directional trade (e.g., "Buy EURUSD"). It will ONLY accept dual-leg hedged orders (e.g., "Buy EURUSD, Sell GBPUSD" with a calculated hedge ratio).
- **Max Risk**: 0.5% of `CURRENT_EQUITY` per pair.
- **Action**: When `Pending_Withdrawal >= INITIAL_DEPOSIT`, pause trading for manual withdrawal.

## Phase 1: Operational Buffer
**Condition**: `TOTAL_WITHDRAWN >= INITIAL_DEPOSIT` AND `BUFFER_POOL < R$ 50,000`
**Objective**: Build a 6-month runway using "House Money".
**Harness Constraints**:
- **Allowed Strategy**: `StatArb` and `Mean Reversion`.
- **Max Risk**: 1.0% of `CURRENT_EQUITY`.

## Phase 2: Income Generation (Rule 2)
**Condition**: `BUFFER_POOL >= R$ 50,000` AND `MONTHLY_NET_PROFIT < R$ 20,000`
**Objective**: Guarantee R$ 20k net.
**Math**: `GROSS_TARGET = (20000 + LLM_COSTS_MONTH + VPS_COSTS_MONTH) / (1 - TAX_RATE)`
**Harness Constraints**:
- **Allowed Strategy**: `VWAP / Order Flow Alignment`.
- **Enforcement**: The Harness calculates the Daily VWAP. If the LLM proposes a BUY below the VWAP, the Harness REJECTS it. The LLM must trade with the institutional trend.
- **Max Risk**: 2.0% of `CURRENT_EQUITY`.
- **Yield Gate**: Once `MONTHLY_GROSS_PROFIT >= GROSS_TARGET`, lock this amount.

## Phase 3: Aggressive Compounding (Rule 3)
**Condition**: `MONTHLY_NET_PROFIT >= R$ 20,000` AND `CURRENT_EQUITY < R$ 5,000,000`
**Objective**: Accelerate to 5M using Alpha.
**Harness Constraints**:
- **Allowed Strategy**: `Trend Following with Pyramiding`.
- **Enforcement**: The Harness FORCES Pyramiding. If a trade reaches 1R (Risk/Reward) in profit, the Harness automatically adds 50% more volume to the position and moves the Stop Loss to breakeven.
- **Max Risk**: 5.0% (calculated ONLY over the surplus equity).