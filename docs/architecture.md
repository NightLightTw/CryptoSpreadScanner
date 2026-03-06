# Architecture

## Components
- `main.py`: lifecycle, polling loop, argument parsing
- `exchange_client.py`: exchange adapters, market symbol resolution, ticker/orderbook fallback, retry and stale handling
- `pricing_engine.py`: strategy formulas, net profit computation, validation and alert gating
- `ui_reporter.py`: terminal rendering and alert output

## Data Flow
1. `main.py` triggers polling every `poll_interval`.
2. `exchange_client.py` fetches quotes from Binance and BitoPro.
3. `pricing_engine.py` evaluates ADA + USDT strategy results.
4. `ui_reporter.py` prints quote table + strategy table + alert.

## Reliability Rules
- Retry each quote request before marking failure.
- If historical quote exists, return `stale=True` quote on fetch failure.
- If bid/ask missing in ticker, use orderbook top-of-book fallback.
- Disallow alert when stale/out-of-sync/invalid.
