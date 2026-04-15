# 02_INTERCEPTOR_SPEC.md: The Harness Middleware

This specification defines the Interceptor. It acts as the ultimate gatekeeper between the Alpha Engine and the MT5 MCP.

## 1. The Wrapper Functions

### `harness_place_order(proposal_payload)`
**Payload Structure**:
```json
{
  "agent_id": "trend_follower_1",
  "symbol": "EURUSD",
  "volume": 1.0,
  "type": "BUY",
  "timeframe": "M5",
  "rationale": "..."
}
```

**Logic Flow (The Gauntlet)**:

1. **Latency Check**: 
   - Ping MT5. If Ping > 100ms -> Convert Market Order to Limit Order. If Ping > 500ms -> REJECT entry.
2. **Multi-Timeframe (MTF) Consensus Check**:
   - Harness fetches D1 and H1 moving averages (e.g., EMA 50) for the `symbol`.
   - If `proposal.type == BUY` but D1 EMA is pointing DOWN -> **REJECT**. Return: *"MTF Consensus failed. Macro trend is bearish."*
3. **Strategy Constraint Check (State Machine)**:
   - If Phase 0: Is this a single-leg trade? -> **REJECT**. Return: *"Phase 0 requires StatArb hedged pairs."*
   - If Phase 2: Is `price < VWAP` and `type == BUY`? -> **REJECT**. Return: *"Phase 2 requires VWAP alignment."*
4. **Dynamic Risk Check**: 
   - Fetch `symbol_info(symbol)`. Calculate exact financial risk in BRL. Ensure it respects the Phase's Max Risk %.
5. **Execution**:
   - Append `deviation` (slippage limit).
   - Call `metatrader_place_market_order`.
6. **Post-Execution (Phase 3 Pyramiding Hook)**:
   - Register the ticket ID in the `PyramidTracker` to monitor for the 1R add-on trigger.

### `harness_get_market_data()`
**Logic Flow**:
Instead of just returning raw candles, the Harness enriches the data to guide the LLM:
1. Fetches OHLCV.
2. Calculates Z-Score (for StatArb), VWAP (for Phase 2), and MTF Trend.
3. Returns the enriched payload so the LLM doesn't have to calculate complex math, reducing hallucination risk.