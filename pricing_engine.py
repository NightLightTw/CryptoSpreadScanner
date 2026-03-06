from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional


@dataclass(frozen=True)
class Quote:
    exchange: str
    symbol: str
    bid: Optional[float]
    ask: Optional[float]
    timestamp_ms: int
    received_timestamp_ms: int = 0
    stale: bool = False
    error: Optional[str] = None


@dataclass(frozen=True)
class MonitorConfig:
    alert_threshold_pct: float = 0.2
    trade_size_usdt: float = 1000.0
    slippage_bps: float = 2.0
    max_timestamp_diff_ms: int = 1500
    sync_timestamp_source: str = "received"  # "received" | "exchange"

    # Spot fee defaults (VIP0 base):
    # Binance: maker 0.1%, taker 0.1%
    # BitoPro: maker 0.1%, taker 0.2%
    binance_maker_fee: float = 0.001
    binance_taker_fee: float = 0.001
    bitopro_maker_fee: float = 0.001
    bitopro_taker_fee: float = 0.002


@dataclass(frozen=True)
class StrategyResult:
    name: str
    status: str
    reason: str
    cost_twd: float
    revenue_twd: float
    net_profit_twd: float
    net_profit_pct: float
    threshold_pct: float
    alert: bool


@dataclass(frozen=True)
class FeeScenario:
    label: str
    buy_fee: float
    sell_fee: float


def _invalid_result(name: str, reason: str, threshold_pct: float) -> StrategyResult:
    return StrategyResult(
        name=name,
        status="invalid",
        reason=reason,
        cost_twd=0.0,
        revenue_twd=0.0,
        net_profit_twd=0.0,
        net_profit_pct=0.0,
        threshold_pct=threshold_pct,
        alert=False,
    )


def _is_quote_usable(quote: Quote) -> bool:
    if quote.error:
        return False
    if quote.bid is None or quote.ask is None:
        return False
    if quote.bid <= 0 or quote.ask <= 0:
        return False
    return True


def _has_stale(*quotes: Quote) -> bool:
    return any(q.stale for q in quotes)


def _sync_ts(quote: Quote, source: str) -> int:
    if source == "received":
        return quote.received_timestamp_ms if quote.received_timestamp_ms > 0 else quote.timestamp_ms
    return quote.timestamp_ms


def _is_out_of_sync(max_diff_ms: int, source: str, *quotes: Quote) -> bool:
    ts = [_sync_ts(q, source) for q in quotes if _sync_ts(q, source) > 0]
    if len(ts) < 2:
        return True
    return (max(ts) - min(ts)) > max_diff_ms


def _build_result(
    *,
    name: str,
    cost_twd: float,
    revenue_twd: float,
    threshold_pct: float,
    buy_fee: float,
    sell_fee: float,
    slippage_bps: float,
    stale: bool,
    out_of_sync: bool,
    max_timestamp_diff_ms: int,
) -> StrategyResult:
    slippage_cost = cost_twd * (slippage_bps / 10_000.0)
    net_profit_twd = (revenue_twd * (1.0 - sell_fee)) - (cost_twd * (1.0 + buy_fee)) - slippage_cost
    net_profit_pct = (net_profit_twd / cost_twd) * 100.0 if cost_twd > 0 else 0.0

    status = "ok"
    reason = ""
    if stale:
        status = "stale"
        reason = "one or more quotes are stale"
    if out_of_sync:
        status = "out_of_sync"
        reason = f"quote timestamp gap exceeds {max_timestamp_diff_ms} ms"

    alert = status == "ok" and net_profit_pct >= threshold_pct

    return StrategyResult(
        name=name,
        status=status,
        reason=reason,
        cost_twd=cost_twd,
        revenue_twd=revenue_twd,
        net_profit_twd=net_profit_twd,
        net_profit_pct=net_profit_pct,
        threshold_pct=threshold_pct,
        alert=alert,
    )


def _evaluate_ada_core(
    *,
    strategy_name: str,
    binance_ada_usdt: Quote,
    bitopro_ada_twd: Quote,
    bitopro_usdt_twd: Quote,
    config: MonitorConfig,
    scenario: FeeScenario,
) -> StrategyResult:
    for q in (binance_ada_usdt, bitopro_ada_twd, bitopro_usdt_twd):
        if not _is_quote_usable(q):
            return _invalid_result(strategy_name, f"invalid quote: {q.exchange} {q.symbol}", config.alert_threshold_pct)

    assert binance_ada_usdt.ask is not None
    assert bitopro_ada_twd.bid is not None
    assert bitopro_usdt_twd.ask is not None

    qty_ada = config.trade_size_usdt / binance_ada_usdt.ask
    cost_per_ada_twd = binance_ada_usdt.ask * bitopro_usdt_twd.ask
    revenue_per_ada_twd = bitopro_ada_twd.bid

    cost_twd = qty_ada * cost_per_ada_twd
    revenue_twd = qty_ada * revenue_per_ada_twd

    stale = _has_stale(binance_ada_usdt, bitopro_ada_twd, bitopro_usdt_twd)
    out_of_sync = _is_out_of_sync(
        config.max_timestamp_diff_ms,
        config.sync_timestamp_source,
        binance_ada_usdt,
        bitopro_ada_twd,
        bitopro_usdt_twd,
    )

    return _build_result(
        name=strategy_name,
        cost_twd=cost_twd,
        revenue_twd=revenue_twd,
        threshold_pct=config.alert_threshold_pct,
        buy_fee=scenario.buy_fee,
        sell_fee=scenario.sell_fee,
        slippage_bps=config.slippage_bps,
        stale=stale,
        out_of_sync=out_of_sync,
        max_timestamp_diff_ms=config.max_timestamp_diff_ms,
    )


def _evaluate_usdt_core(
    *,
    strategy_name: str,
    binance_usdt_fdusd: Quote,
    bitopro_usdt_twd: Quote,
    config: MonitorConfig,
    scenario: FeeScenario,
) -> StrategyResult:
    for q in (binance_usdt_fdusd, bitopro_usdt_twd):
        if not _is_quote_usable(q):
            return _invalid_result(strategy_name, f"invalid quote: {q.exchange} {q.symbol}", config.alert_threshold_pct)

    assert binance_usdt_fdusd.ask is not None
    assert bitopro_usdt_twd.ask is not None
    assert bitopro_usdt_twd.bid is not None

    qty_usdt = config.trade_size_usdt
    cost_per_usdt_twd = bitopro_usdt_twd.ask * binance_usdt_fdusd.ask
    revenue_per_usdt_twd = bitopro_usdt_twd.bid

    cost_twd = qty_usdt * cost_per_usdt_twd
    revenue_twd = qty_usdt * revenue_per_usdt_twd

    stale = _has_stale(binance_usdt_fdusd, bitopro_usdt_twd)
    out_of_sync = _is_out_of_sync(
        config.max_timestamp_diff_ms,
        config.sync_timestamp_source,
        binance_usdt_fdusd,
        bitopro_usdt_twd,
    )

    return _build_result(
        name=strategy_name,
        cost_twd=cost_twd,
        revenue_twd=revenue_twd,
        threshold_pct=config.alert_threshold_pct,
        buy_fee=scenario.buy_fee,
        sell_fee=scenario.sell_fee,
        slippage_bps=config.slippage_bps,
        stale=stale,
        out_of_sync=out_of_sync,
        max_timestamp_diff_ms=config.max_timestamp_diff_ms,
    )


def evaluate_all(quotes: Dict[str, Quote], config: MonitorConfig) -> Dict[str, StrategyResult]:
    scenarios = [
        FeeScenario("TAKER", buy_fee=config.binance_taker_fee, sell_fee=config.bitopro_taker_fee),
        FeeScenario("MAKER", buy_fee=config.binance_maker_fee, sell_fee=config.bitopro_maker_fee),
    ]

    results: Dict[str, StrategyResult] = {}
    for sc in scenarios:
        ada_name = f"ADA_{sc.label}"
        usdt_name = f"USDT_{sc.label}"
        results[ada_name] = _evaluate_ada_core(
            strategy_name=ada_name,
            binance_ada_usdt=quotes["binance:ADA/USDT"],
            bitopro_ada_twd=quotes["bitopro:ADA/TWD"],
            bitopro_usdt_twd=quotes["bitopro:USDT/TWD"],
            config=config,
            scenario=sc,
        )
        results[usdt_name] = _evaluate_usdt_core(
            strategy_name=usdt_name,
            binance_usdt_fdusd=quotes["binance:USDT/FDUSD"],
            bitopro_usdt_twd=quotes["bitopro:USDT/TWD"],
            config=config,
            scenario=sc,
        )

    return results


def evaluate_ada_strategy(
    *,
    binance_ada_usdt: Quote,
    bitopro_ada_twd: Quote,
    bitopro_usdt_twd: Quote,
    config: MonitorConfig,
) -> StrategyResult:
    # Backward-compatible helper: uses taker fees.
    scenario = FeeScenario("TAKER", buy_fee=config.binance_taker_fee, sell_fee=config.bitopro_taker_fee)
    return _evaluate_ada_core(
        strategy_name="ADA_TAKER",
        binance_ada_usdt=binance_ada_usdt,
        bitopro_ada_twd=bitopro_ada_twd,
        bitopro_usdt_twd=bitopro_usdt_twd,
        config=config,
        scenario=scenario,
    )


def evaluate_usdt_strategy(
    *,
    binance_usdt_fdusd: Quote,
    bitopro_usdt_twd: Quote,
    config: MonitorConfig,
) -> StrategyResult:
    # Backward-compatible helper: uses taker fees.
    scenario = FeeScenario("TAKER", buy_fee=config.binance_taker_fee, sell_fee=config.bitopro_taker_fee)
    return _evaluate_usdt_core(
        strategy_name="USDT_TAKER",
        binance_usdt_fdusd=binance_usdt_fdusd,
        bitopro_usdt_twd=bitopro_usdt_twd,
        config=config,
        scenario=scenario,
    )
