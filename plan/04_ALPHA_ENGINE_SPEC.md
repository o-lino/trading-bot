# 04_ALPHA_ENGINE_SPEC.md: Quantitative Strategies & Allocation

This specification defines the mathematical engines that generate Alpha. The Builder must implement these algorithms deterministically.

## 1. Multi-Armed Bandit Allocator (UCB1)
The Harness manages an ensemble of LLM Agents. It allocates capital using the Upper Confidence Bound (UCB1) algorithm to balance exploration (trying different agents) and exploitation (funding the winning agent).

**Math**:
`Score_i = Average_Profit_i + C * sqrt(ln(Total_Trades) / Trades_i)`
- `Average_Profit_i`: The historical win rate/profit factor of Agent `i`.
- `C`: Exploration parameter (e.g., 2.0).
- **Action**: The Harness routes 80% of the available Phase Margin to the Agent with the highest `Score_i`.

## 2. Statistical Arbitrage (Phase 0 & 1)
**Logic**: Trades the spread between two cointegrated assets (e.g., ITUB4 and BBDC4, or EURUSD and GBPUSD).
**Math**:
1. Calculate the Spread: `Spread = Price_A - (Hedge_Ratio * Price_B)`
2. Calculate Z-Score: `Z = (Spread - Mean(Spread)) / StdDev(Spread)`
3. **Harness Rule**: 
   - If `Z > 2.0`: Sell A, Buy B.
   - If `Z < -2.0`: Buy A, Sell B.
   - If `Z crosses 0`: Close both positions.

## 3. VWAP Alignment (Phase 2)
**Logic**: Volume Weighted Average Price represents the institutional average.
**Math**: `VWAP = Sum(Price * Volume) / Sum(Volume)`
**Harness Rule**:
- If `Current_Price > VWAP`: Only BUY proposals are accepted.
- If `Current_Price < VWAP`: Only SELL proposals are accepted.

## 4. Pyramiding & Trailing Stops (Phase 3)
**Logic**: Maximize winning trades by adding to them using floating profit.
**Harness Rule**:
1. LLM opens BUY at 100. Stop Loss at 90. Risk = 10 points (1R).
2. Price reaches 110 (+1R).
3. **Harness Auto-Action**: 
   - Moves Stop Loss of original position to 100 (Breakeven).
   - Opens a NEW BUY order with 50% of the original volume at 110. Stop Loss at 100.
4. **Trailing Stop**: Harness trails the stop loss of all positions by 1R behind the highest high.