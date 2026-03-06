# Decision Log

## 2026-03-06
- Chose REST polling every 1 second for v1 simplicity and stability.
- Included fee + slippage in net profit calculation.
- Alert threshold default set to 0.2%.
- USDT benchmark uses Binance `FDUSD/USDT` inversion when direct `USDT/FDUSD` is unavailable.
- For BitoPro null ticker bid/ask, fallback to orderbook top-of-book.
