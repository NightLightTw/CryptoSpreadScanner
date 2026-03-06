from pricing_engine import MonitorConfig, Quote, evaluate_ada_strategy, evaluate_all, evaluate_usdt_strategy


def quote(exchange: str, symbol: str, bid: float, ask: float, ts: int, stale: bool = False) -> Quote:
    return Quote(exchange=exchange, symbol=symbol, bid=bid, ask=ask, timestamp_ms=ts, stale=stale)


def test_multi_symbol_ranking_uses_requested_symbols() -> None:
    cfg = MonitorConfig(
        alert_threshold_pct=0.2,
        trade_size_usdt=1000.0,
        slippage_bps=0.0,
        symbols=("ADA", "BTC"),
        binance_maker_fee=0.0,
        binance_taker_fee=0.0,
        bitopro_maker_fee=0.0,
        bitopro_taker_fee=0.0,
    )
    quotes = {
        "binance:ADA/USDT": quote("binance", "ADA/USDT", bid=0.5, ask=0.5, ts=1000),
        "bitopro:ADA/USDT": quote("bitopro", "ADA/USDT", bid=0.52, ask=0.53, ts=1100),
        "binance:BTC/USDT": quote("binance", "BTC/USDT", bid=50000, ask=50000, ts=1000),
        "bitopro:BTC/USDT": quote("bitopro", "BTC/USDT", bid=49900, ask=50100, ts=1100),
    }
    results = evaluate_all(quotes, cfg)

    assert set(results.keys()) == {"ADA_MAKER", "ADA_TAKER", "BTC_MAKER", "BTC_TAKER"}
    assert results["ADA_TAKER"].net_profit_pct > 0
    assert results["BTC_TAKER"].net_profit_pct < 0


def test_missing_symbol_quote_returns_invalid_for_both_fee_scenarios() -> None:
    cfg = MonitorConfig(symbols=("ADA", "SOL"))
    quotes = {
        "binance:ADA/USDT": quote("binance", "ADA/USDT", bid=0.5, ask=0.5, ts=1000),
        "bitopro:ADA/USDT": quote("bitopro", "ADA/USDT", bid=0.5, ask=0.51, ts=1000),
    }
    results = evaluate_all(quotes, cfg)

    assert results["SOL_MAKER"].status == "invalid"
    assert "missing quote" in results["SOL_MAKER"].reason
    assert results["SOL_TAKER"].status == "invalid"


def test_orderbook_model_uses_depth_and_ignores_fixed_slippage_bps() -> None:
    cfg = MonitorConfig(
        alert_threshold_pct=0.2,
        trade_size_usdt=1000.0,
        slippage_model="orderbook",
        slippage_bps=100.0,  # should be ignored in orderbook model
        max_timestamp_diff_ms=1500,
        sync_timestamp_source="received",
        symbols=("ADA",),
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
        "bitopro:ADA/USDT": Quote(
            exchange="bitopro",
            symbol="ADA/USDT",
            bid=0.52,
            ask=0.53,
            timestamp_ms=1000,
            received_timestamp_ms=1000,
            bids=((0.52, 5000.0),),
        ),
    }

    results = evaluate_all(quotes, cfg)
    assert results["ADA_TAKER"].status == "ok"
    assert results["ADA_TAKER"].slippage_twd == 0.0
    assert results["ADA_TAKER"].net_profit_pct > 0


def test_orderbook_model_returns_invalid_when_depth_insufficient() -> None:
    cfg = MonitorConfig(
        alert_threshold_pct=0.2,
        trade_size_usdt=1000.0,
        slippage_model="orderbook",
        max_timestamp_diff_ms=1500,
        symbols=("ADA",),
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
            bid=31.8,
            ask=31.9,
            timestamp_ms=1000,
        ),
        config=cfg,
    )
    assert result.status == "invalid"


def test_stale_disables_alert() -> None:
    cfg = MonitorConfig(alert_threshold_pct=0.2, symbols=("ADA",))

    result = evaluate_ada_strategy(
        binance_ada_usdt=quote("binance", "ADA/USDT", bid=1.0, ask=1.0, ts=1000, stale=True),
        bitopro_ada_usdt=quote("bitopro", "ADA/USDT", bid=1.2, ask=1.2, ts=1050),
        bitopro_usdt_twd=quote("bitopro", "USDT/TWD", bid=32.0, ask=32.1, ts=1050),
        config=cfg,
    )

    assert result.status == "stale"
    assert result.alert is False


def test_legacy_usdt_strategy_is_disabled() -> None:
    cfg = MonitorConfig(alert_threshold_pct=0.2)
    result = evaluate_usdt_strategy(
        binance_usdt_fdusd=quote("binance", "USDT/FDUSD", bid=1.0, ask=1.0, ts=1000),
        bitopro_usdt_twd=quote("bitopro", "USDT/TWD", bid=31.8, ask=31.9, ts=1000),
        config=cfg,
    )
    assert result.status == "invalid"
