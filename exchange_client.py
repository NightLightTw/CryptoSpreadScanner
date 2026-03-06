from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from typing import Dict, Tuple

from pricing_engine import Quote


@dataclass(frozen=True)
class QuoteRequest:
    exchange: str
    symbol: str


class ExchangeClient:
    def __init__(
        self,
        *,
        retries: int = 2,
        retry_delay_sec: float = 0.2,
        timeout_ms: int = 10_000,
        stale_after_failures: int = 1,
    ) -> None:
        self._retries = retries
        self._retry_delay_sec = retry_delay_sec
        self._timeout_ms = timeout_ms
        self._stale_after_failures = stale_after_failures

        self._exchanges: Dict[str, object] = {}
        self._last_good_quotes: Dict[str, Quote] = {}
        self._error_counts: Dict[str, int] = {}

    async def init(self) -> None:
        try:
            import ccxt.async_support as ccxt_async
        except ImportError as exc:
            raise RuntimeError(
                "ccxt is not installed. Install dependencies with: pip install -r requirements.txt"
            ) from exc

        self._exchanges["binance"] = ccxt_async.binance(
            {"enableRateLimit": True, "timeout": self._timeout_ms}
        )
        self._exchanges["bitopro"] = ccxt_async.bitopro(
            {"enableRateLimit": True, "timeout": self._timeout_ms}
        )

        await asyncio.gather(*(ex.load_markets() for ex in self._exchanges.values()))

    async def close(self) -> None:
        await asyncio.gather(*(ex.close() for ex in self._exchanges.values()), return_exceptions=True)

    @property
    def error_counts(self) -> Dict[str, int]:
        return dict(self._error_counts)

    async def fetch_snapshot(self) -> Dict[str, Quote]:
        requests = [
            QuoteRequest("binance", "ADA/USDT"),
            QuoteRequest("binance", "USDT/FDUSD"),
            QuoteRequest("bitopro", "ADA/TWD"),
            QuoteRequest("bitopro", "USDT/TWD"),
        ]

        tasks = [self._fetch_quote(req) for req in requests]
        quotes = await asyncio.gather(*tasks)

        return {f"{q.exchange}:{q.symbol}": q for q in quotes}

    async def _fetch_quote(self, req: QuoteRequest) -> Quote:
        key = f"{req.exchange}:{req.symbol}"

        for attempt in range(self._retries + 1):
            try:
                exchange = self._exchanges[req.exchange]
                actual_symbol, invert = self._resolve_symbol(exchange, req.symbol)
                bid, ask, ts = await self._fetch_best_bid_ask(exchange, actual_symbol)
                recv_ts = int(time.time() * 1000)

                if invert:
                    if bid <= 0 or ask <= 0:
                        raise ValueError("cannot invert non-positive bid/ask")
                    # If we fetched A/B but need B/A, invert and swap sides.
                    bid, ask = 1.0 / ask, 1.0 / bid

                quote = Quote(
                    exchange=req.exchange,
                    symbol=req.symbol,
                    bid=bid,
                    ask=ask,
                    timestamp_ms=ts,
                    received_timestamp_ms=recv_ts,
                    stale=False,
                    error=None,
                )
                self._last_good_quotes[key] = quote
                self._error_counts[key] = 0
                return quote
            except Exception as exc:  # noqa: BLE001
                if attempt < self._retries:
                    await asyncio.sleep(self._retry_delay_sec * (attempt + 1))
                    continue

                self._error_counts[key] = self._error_counts.get(key, 0) + 1
                previous = self._last_good_quotes.get(key)
                if previous and self._error_counts[key] >= self._stale_after_failures:
                    return Quote(
                        exchange=previous.exchange,
                        symbol=previous.symbol,
                        bid=previous.bid,
                        ask=previous.ask,
                        timestamp_ms=previous.timestamp_ms,
                        received_timestamp_ms=int(time.time() * 1000),
                        stale=True,
                        error=None,
                    )

                return Quote(
                    exchange=req.exchange,
                    symbol=req.symbol,
                    bid=None,
                    ask=None,
                    timestamp_ms=int(time.time() * 1000),
                    received_timestamp_ms=int(time.time() * 1000),
                    stale=False,
                    error=str(exc),
                )

    def _resolve_symbol(self, exchange: object, symbol: str) -> Tuple[str, bool]:
        markets = getattr(exchange, "markets", {})
        if symbol in markets:
            return symbol, False
        if "/" not in symbol:
            raise ValueError(f"invalid symbol format: {symbol}")
        base, quote = symbol.split("/")
        inverse = f"{quote}/{base}"
        if inverse in markets:
            return inverse, True
        raise ValueError(f"symbol not found in exchange markets: {symbol}")

    async def _fetch_best_bid_ask(self, exchange: object, symbol: str) -> Tuple[float, float, int]:
        ticker = await exchange.fetch_ticker(symbol)
        ts = int(ticker.get("timestamp") or (time.time() * 1000))
        bid = ticker.get("bid")
        ask = ticker.get("ask")
        if bid is not None and ask is not None:
            return float(bid), float(ask), ts

        # Some exchanges (e.g. BitoPro) may return null bid/ask on fetch_ticker.
        order_book = await exchange.fetch_order_book(symbol, limit=5)
        bids = order_book.get("bids") or []
        asks = order_book.get("asks") or []
        if not bids or not asks:
            raise ValueError("order book missing bids or asks")

        best_bid = float(bids[0][0])
        best_ask = float(asks[0][0])
        ob_ts = int(order_book.get("timestamp") or ts)
        return best_bid, best_ask, ob_ts
