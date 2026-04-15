# 00_ARCHITECTURE.md: Institutional System Design

## 1. The "Agent = Model + Harness" Architecture
In a standard retail setup, a single LLM trading bot reads market data and calls `metatrader_place_market_order`. This is dangerous and mathematically flawed.

In our institutional architecture, the system is divided into four layers:

### Layer 1: The Ensemble of Agents (The Brains)
Instead of one LLM, we have a pool of specialized agents:
- **Agent A (StatArb)**: Looks for cointegration and mean reversion in pairs.
- **Agent B (Trend Follower)**: Looks for momentum and institutional flow.
- **Agent C (Mean Reversion)**: Trades ranges and standard deviation extremes.
- **Constraint**: They do NOT have direct access to MT5. They propose trades to the Alpha Engine.

### Layer 1.5: The Alpha Engine (The Allocator)
- Uses a **Multi-Armed Bandit (UCB1)** algorithm to dynamically allocate margin to the best-performing agent in real-time.
- If the market is trending, Agent B gets 80% of the buying power. If lateral, Agent A and C get the power.

### Layer 2: The Trading Harness (The Shield & Enforcer)
- A deterministic middleware that intercepts every trade proposal.
- **Multi-Timeframe Consensus**: Rejects trades if the macro timeframe (e.g., D1) contradicts the micro timeframe (e.g., M5).
- **Strategy Enforcer**: Forces specific strategies based on the State Machine (e.g., blocks directional trades in Phase 0).
- **Latency & Execution Layer**: Monitors ping, enforces slippage limits, and converts market orders to limit orders during high latency.
- **Dynamic Asset Layer**: Fetches `symbol_info` dynamically to normalize risk across any asset.

### Layer 3: The MetaTrader 5 MCP (The Execution)
- The actual connection to the broker. Executes validated orders.

## 2. The 3 Golden Rules & Architectural Mapping

| Golden Rule | Phase | Enforced Strategy | Description |
| :--- | :--- | :--- | :--- |
| **1. Fast ROI** | `Phase 0 & 1` | **StatArb (Market Neutral)** | 100% of profits locked for withdrawal. Directional risk is blocked. |
| **2. R$ 20k Net** | `Phase 2` | **VWAP / Order Flow** | Trades must align with institutional average price. Locks capital once 20k is hit. |
| **3. R$ 5M Stop** | `Phase 3` | **Trend + Pyramiding** | Aggressive compounding using floating profit. Emergency Daemon triggers at 5M. |

## 3. Component Diagram
```text
[Agent A]  [Agent B]  [Agent C]
    \          |          /
     v         v         v
   [ALPHA ENGINE (Bandit Allocator)]
               | (Winning Proposal)
               v
[HARNESS INTERCEPTOR] <--- Reads State from [STATE MACHINE]
               | (Validates: MTF Consensus? Phase Strategy Match? Ping < 50ms?)
               v
          [MT5 MCP] ---> Executes Trade
               |
               v
[EMERGENCY DAEMON] ---> Polls MT5 Equity. Triggers Global Flatten at 5M.
```