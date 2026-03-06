# Risk Register

| ID | Risk | Impact | Mitigation |
|---|---|---|---|
| R1 | Exchange API instability / DNS failures | Missing/invalid quotes | Retry, stale mode, error counters, runbook recovery |
| R2 | Symbol availability changes | Broken strategy path | Market-load validation + symbol inversion fallback |
| R3 | Bid/ask unavailable from ticker endpoint | Invalid pricing | Orderbook fallback for best bid/ask |
| R4 | False signal due to async quote timing | Wrong alert | out-of-sync gating via timestamp threshold |
| R5 | Fee/slippage mismatch with real execution | Overestimated profit | Configurable fee/slippage and conservative defaults |
