from pricing_engine import MonitorConfig, Quote, evaluate_ada_strategy, evaluate_all, evaluate_usdt_strategy


def quote(exchange: str, symbol: str, bid: float, ask: float, ts: int, stale: bool = False) -> Quote:
    return Quote(exchange=exchange, symbol=symbol, bid=bid, ask=ask, timestamp_ms=ts, stale=stale)


def test_ada_positive_profit_alert_triggers() -> None:
    cfg = MonitorConfig(
        alert_threshold_pct=0.2,
        trade_size_usdt=1000.0,
        binance_taker_fee=0.001,
        bitopro_taker_fee=0.001,
        slippage_bps=1.0,
        max_timestamp_diff_ms=1500,
    )

    result = evaluate_ada_strategy(
        binance_ada_usdt=quote("binance", "ADA/USDT", bid=0.50, ask=0.50, ts=1000),
        bitopro_ada_usdt=quote("bitopro", "ADA/USDT", bid=0.52, ask=0.53, ts=1400),
        bitopro_usdt_twd=quote("bitopro", "USDT/TWD", bid=32.9, ask=33.0, ts=1300),
        config=cfg,
    )

    assert result.status == "ok"
    assert result.net_profit_pct > 0.2
    assert result.alert is True


def test_usdt_negative_profit_no_alert() -> None:
    cfg = MonitorConfig(
        alert_threshold_pct=0.2,
        trade_size_usdt=1000.0,
        binance_taker_fee=0.001,
        bitopro_taker_fee=0.0015,
        slippage_bps=2.0,
        max_timestamp_diff_ms=1500,
    )

    result = evaluate_usdt_strategy(
        binance_usdt_fdusd=quote("binance", "USDT/FDUSD", bid=0.999, ask=1.001, ts=2000),
        bitopro_usdt_twd=quote("bitopro", "USDT/TWD", bid=32.90, ask=33.00, ts=2100),
        config=cfg,
    )

    assert result.status == "ok"
    assert result.net_profit_pct < 0
    assert result.alert is False


def test_out_of_sync_disables_alert() -> None:
    cfg = MonitorConfig(
        alert_threshold_pct=0.2,
        trade_size_usdt=1000.0,
        binance_taker_fee=0.0,
        bitopro_taker_fee=0.0,
        slippage_bps=0.0,
        max_timestamp_diff_ms=500,
    )

    result = evaluate_ada_strategy(
        binance_ada_usdt=quote("binance", "ADA/USDT", bid=0.50, ask=0.50, ts=1000),
        bitopro_ada_usdt=quote("bitopro", "ADA/USDT", bid=0.52, ask=0.53, ts=3000),
        bitopro_usdt_twd=quote("bitopro", "USDT/TWD", bid=33.0, ask=33.0, ts=1200),
        config=cfg,
    )

    assert result.status == "out_of_sync"
    assert result.alert is False


def test_stale_disables_alert() -> None:
    cfg = MonitorConfig(alert_threshold_pct=0.2)

    result = evaluate_usdt_strategy(
        binance_usdt_fdusd=quote("binance", "USDT/FDUSD", bid=1.0, ask=1.0, ts=1000, stale=True),
        bitopro_usdt_twd=quote("bitopro", "USDT/TWD", bid=33.2, ask=33.0, ts=1050),
        config=cfg,
    )

    assert result.status == "stale"
    assert result.alert is False


def test_maker_result_is_better_than_taker_with_lower_fees() -> None:
    cfg = MonitorConfig(
        alert_threshold_pct=0.2,
        trade_size_usdt=1000.0,
        slippage_bps=2.0,
        max_timestamp_diff_ms=1500,
        binance_maker_fee=0.0005,
        binance_taker_fee=0.001,
        bitopro_maker_fee=0.001,
        bitopro_taker_fee=0.002,
    )
    quotes = {
        "binance:ADA/USDT": quote("binance", "ADA/USDT", bid=0.2716, ask=0.2717, ts=1000),
        "binance:USDT/FDUSD": quote("binance", "USDT/FDUSD", bid=0.9997, ask=0.9998, ts=1100),
        "bitopro:ADA/USDT": quote("bitopro", "ADA/USDT", bid=0.2722, ask=0.2728, ts=1200),
        "bitopro:USDT/TWD": quote("bitopro", "USDT/TWD", bid=31.761, ask=31.771, ts=1300),
    }
    results = evaluate_all(quotes, cfg)
    assert results["ADA_MAKER"].net_profit_pct > results["ADA_TAKER"].net_profit_pct
    assert results["USDT_MAKER"].net_profit_pct > results["USDT_TAKER"].net_profit_pct


def test_received_timestamp_sync_avoids_false_out_of_sync() -> None:
    cfg = MonitorConfig(
        alert_threshold_pct=0.2,
        trade_size_usdt=1000.0,
        slippage_bps=0.0,
        max_timestamp_diff_ms=500,
        sync_timestamp_source="received",
        binance_taker_fee=0.0,
        bitopro_taker_fee=0.0,
    )
    result = evaluate_ada_strategy(
        binance_ada_usdt=Quote(
            exchange="binance",
            symbol="ADA/USDT",
            bid=0.5,
            ask=0.5,
            timestamp_ms=1000,
            received_timestamp_ms=10000,
        ),
        bitopro_ada_usdt=Quote(
            exchange="bitopro",
            symbol="ADA/USDT",
            bid=0.52,
            ask=0.53,
            timestamp_ms=3000,
            received_timestamp_ms=10100,
        ),
        bitopro_usdt_twd=Quote(
            exchange="bitopro",
            symbol="USDT/TWD",
            bid=33.0,
            ask=33.0,
            timestamp_ms=1200,
            received_timestamp_ms=10200,
        ),
        config=cfg,
    )
    assert result.status == "ok"


def test_orderbook_model_uses_depth_and_ignores_fixed_slippage_bps() -> None:
    cfg = MonitorConfig(
        alert_threshold_pct=0.2,
        trade_size_usdt=1000.0,
        slippage_model="orderbook",
        slippage_bps=100.0,  # should be ignored in orderbook model
        max_timestamp_diff_ms=1500,
        sync_timestamp_source="received",
        binance_taker_fee=0.0,
        bitopro_taker_fee=0.0,
    )
    quotes = {
        "binance:ADA/USDT": Quote(
            exchange="binance",
            symbol="ADA/USDT",
            bid=0.5,
            ask=0.5,
            timestamp_ms=1000,
            received_timestamp_ms=1000,
            asks=((0.5, 2000.0),),
        ),
        "binance:USDT/FDUSD": Quote(
            exchange="binance",
            symbol="USDT/FDUSD",
            bid=1.0,
            ask=1.0,
            timestamp_ms=1000,
            received_timestamp_ms=1000,
            asks=((1.0, 5000.0),),
        ),
        "bitopro:ADA/USDT": Quote(
            exchange="bitopro",
            symbol="ADA/USDT",
            bid=0.52,
            ask=0.53,
            timestamp_ms=1000,
            received_timestamp_ms=1000,
            bids=((0.52, 5000.0),),
        ),
        "bitopro:USDT/TWD": Quote(
            exchange="bitopro",
            symbol="USDT/TWD",
            bid=33.2,
            ask=33.0,
            timestamp_ms=1000,
            received_timestamp_ms=1000,
            bids=((33.2, 5000.0),),
            asks=((33.0, 5000.0),),
        ),
    }

    results = evaluate_all(quotes, cfg)
    assert results["ADA_TAKER"].status == "ok"
    assert results["USDT_TAKER"].status == "ok"
    assert results["ADA_TAKER"].net_profit_pct > 0


def test_orderbook_model_returns_invalid_when_depth_insufficient() -> None:
    cfg = MonitorConfig(
        alert_threshold_pct=0.2,
        trade_size_usdt=1000.0,
        slippage_model="orderbook",
        max_timestamp_diff_ms=1500,
    )
    result = evaluate_ada_strategy(
        binance_ada_usdt=Quote(
            exchange="binance",
            symbol="ADA/USDT",
            bid=0.5,
            ask=0.5,
            timestamp_ms=1000,
            asks=((0.5, 100.0),),  # insufficient depth for 1000 USDT budget
        ),
        bitopro_ada_usdt=Quote(
            exchange="bitopro",
            symbol="ADA/USDT",
            bid=0.52,
            ask=0.53,
            timestamp_ms=1000,
            bids=((0.52, 10000.0),),
        ),
        bitopro_usdt_twd=Quote(
            exchange="bitopro",
            symbol="USDT/TWD",
            bid=33.2,
            ask=33.0,
            timestamp_ms=1000,
            asks=((33.0, 10000.0),),
        ),
        config=cfg,
    )
    assert result.status == "invalid"
