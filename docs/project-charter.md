# Project Charter

## Project
Binance -> BitoPro Premium Monitor (ADA + USDT)

## Goal
Provide real-time, decision-support monitoring for potential premium/arbitrage opportunities:
- ADA path: buy on Binance, sell on BitoPro
- USDT path: benchmark via Binance FDUSD/USDT and sell reference on BitoPro

## Success Metrics
- Market snapshot refresh <= 1 second (configurable)
- Stable runtime with retry/fallback handling
- Alert signal produced only when data is valid and synchronized
- Formula correctness covered by tests

## Scope (v1)
- CLI real-time dashboard
- Fee + slippage-aware profitability computation
- Stale/out-of-sync protection
- Read-only market data monitoring (no order placement)

## Out of Scope (v1)
- Auto trading
- Web UI / Telegram bot
- Multi-exchange portfolio routing

## Stakeholder
- Owner: Zizhong
- System: Python + ccxt market-data monitor
