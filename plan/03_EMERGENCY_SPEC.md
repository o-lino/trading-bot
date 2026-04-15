# 03_EMERGENCY_SPEC.md: Circuit Breakers & The 5M Stop

This specification defines the `Emergency Daemon`. This is a completely isolated script/process that runs parallel to the trading bot. Its only job is to protect the account from catastrophic failure, network drops, and to enforce Rule 3 (The R$ 5M Exit).

## 1. The Daemon Loop
The daemon runs an infinite loop, polling the MT5 MCP every 1000ms (1 second).

```python
while True:
    ping = check_mt5_connection()
    if ping == "TIMEOUT":
        handle_connection_drop()
        continue

    account = metatrader_get_account_info()
    equity = account['equity']
    
    check_rule_3_exit(equity)
    check_daily_drawdown(account)
    
    sleep(1)
```

## 2. Rule 3: The Global Flatten (R$ 5M Stop)
**Condition**: `equity >= 5000000.00`
**Action Sequence (MUST BE EXACT)**:
1. Log: `"CRITICAL: R$ 5M TARGET REACHED. INITIATING GLOBAL FLATTEN."`
2. Call `metatrader_close_all_positions()`.
3. Call `metatrader_cancel_all_pending_orders()`.
4. Verify: Call `metatrader_get_all_positions()`. If length > 0, retry step 2 aggressively.
5. **Revoke Access**: Delete or scramble the MT5 API credentials/tokens in the environment variables to physically prevent the LLM from trading again.
6. Send notification (Email/Telegram) to the operator: *"Target Reached. Trading permanently halted."*
7. `sys.exit(0)`

## 3. The Daily Drawdown Circuit Breaker
Even with the Interceptor, market gaps or black swan events can cause massive losses.
**Condition**: `(Start_of_Day_Equity - Current_Equity) / Start_of_Day_Equity >= 0.02` (2% Daily Drawdown).
**Action Sequence**:
1. Call `metatrader_close_all_positions()`.
2. Call `metatrader_cancel_all_pending_orders()`.
3. Lock the Harness State to `HALTED`.
4. The LLM will receive *"SYSTEM HALTED: Daily drawdown limit reached"* for any subsequent requests.
5. Requires manual human intervention to restart the next day.

## 4. Connection Drop (Ping Timeout) Handler
If the MT5 terminal loses connection to the broker, or the Harness loses connection to MT5:
**Condition**: Ping > 5000ms or Timeout.
**Action Sequence**:
1. The Daemon cannot close positions if the broker is unreachable, but it MUST lock the Harness State to `NETWORK_FAILURE`.
2. The LLM is blocked from generating any new trade proposals.
3. Once the connection is restored, the Daemon evaluates if the `Daily Drawdown` was breached during the blackout. If yes, execute Circuit Breaker. If no, resume normal operations.