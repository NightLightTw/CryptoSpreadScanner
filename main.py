from __future__ import annotations

import argparse
import asyncio
import contextlib
import time
from datetime import datetime

from arguments import parse_args
from exchange_client import ExchangeClient
from fee_profiles import (
    resolve_binance_fees,
    resolve_bitopro_fees,
)
from fee_table_checker import run_startup_fee_checks
from pricing_engine import MonitorConfig, evaluate_all
from ui_reporter import UiReporter


async def run_monitor(args: argparse.Namespace) -> None:
    if not args.skip_fee_check:
        check_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{check_time}] Startup fee table checks")
        for result in run_startup_fee_checks():
            print(f"- {result.exchange}: {result.status.upper()} | {result.detail}")
        print()

    requested_symbols = tuple(s.strip().upper() for s in args.symbols.split(",") if s.strip())

    binance_maker_fee = args.binance_maker_fee
    binance_taker_fee = args.binance_taker_fee
    bitopro_maker_fee = args.bitopro_maker_fee
    bitopro_taker_fee = args.bitopro_taker_fee
    binance_profile = "CUSTOM"
    bitopro_profile = "CUSTOM"

    # VIP-based presets (if provided).
    if args.binance_vip is not None:
        binance_tier = resolve_binance_fees(args.binance_vip, args.use_bnb_discount)
        binance_maker_fee = binance_tier.maker_fee
        binance_taker_fee = binance_tier.taker_fee
        binance_profile = f"VIP{args.binance_vip}{'+BNB' if args.use_bnb_discount else ''}"
    if args.bitopro_vip is not None:
        bitopro_tier = resolve_bitopro_fees(args.bitopro_vip, args.use_bito_discount)
        bitopro_maker_fee = bitopro_tier.maker_fee
        bitopro_taker_fee = bitopro_tier.taker_fee
        bitopro_profile = f"VIP{args.bitopro_vip}{'+BITO' if args.use_bito_discount else ''}"

    # Backward compatibility: old args override both sides.
    if args.fee_binance is not None:
        binance_maker_fee = args.fee_binance
        binance_taker_fee = args.fee_binance
        binance_profile = "LEGACY_FIXED"
    if args.fee_bitopro is not None:
        bitopro_maker_fee = args.fee_bitopro
        bitopro_taker_fee = args.fee_bitopro
        bitopro_profile = "LEGACY_FIXED"

    # Fee discount switches apply to custom/manual mode.
    if args.use_bnb_discount and args.binance_vip is None:
        # Binance spot BNB fee payment commonly gives 25% discount.
        binance_maker_fee *= 0.75
        binance_taker_fee *= 0.75
        binance_profile = "CUSTOM+BNB"
    if args.use_bito_discount and args.bitopro_vip is None:
        # BitoPro BITO fee deduction commonly gives 20% discount.
        bitopro_maker_fee *= 0.8
        bitopro_taker_fee *= 0.8
        bitopro_profile = "CUSTOM+BITO"

    fee_summary = (
        f"Binance[{binance_profile}] maker/taker={binance_maker_fee*100:.3f}%/{binance_taker_fee*100:.3f}% | "
        f"BitoPro[{bitopro_profile}] maker/taker={bitopro_maker_fee*100:.3f}%/{bitopro_taker_fee*100:.3f}% | "
        f"sync_ts={args.sync_timestamp_source} | slip={args.slippage_model}"
        + (f"(depth={args.orderbook_depth})" if args.slippage_model == "orderbook" else "")
    )

    client = ExchangeClient(
        retries=args.retries,
        retry_delay_sec=args.retry_delay_sec,
        timeout_ms=args.timeout_ms,
        include_orderbook=args.slippage_model == "orderbook",
        orderbook_depth=args.orderbook_depth,
        symbols=requested_symbols,
    )
    reporter = UiReporter(enable_color=not args.no_color, top_n=args.top_n)

    await client.init()
    if not client.active_bases:
        raise RuntimeError("no common Binance/BitoPro * /USDT symbols found for requested --symbols")

    config = MonitorConfig(
        alert_threshold_pct=args.alert_threshold,
        trade_size_usdt=args.trade_size_usdt,
        slippage_model=args.slippage_model,
        slippage_bps=args.slippage_bps,
        max_timestamp_diff_ms=args.max_timestamp_diff_ms,
        sync_timestamp_source=args.sync_timestamp_source,
        symbols=client.active_bases,
        binance_maker_fee=binance_maker_fee,
        binance_taker_fee=binance_taker_fee,
        bitopro_maker_fee=bitopro_maker_fee,
        bitopro_taker_fee=bitopro_taker_fee,
    )
    assumptions_summary = (
        f"one-order size={config.trade_size_usdt:.2f} USDT | "
        f"symbols={','.join(config.symbols)} | "
        "all PnL in USDT | "
        "path: buy <BASE>/USDT@Binance -> sell <BASE>/USDT@BitoPro | "
        "ranking: NET(%) desc | "
        "net = edge - buy_fee - sell_fee - slip"
    )

    try:
        while True:
            started = time.monotonic()

            quotes = await client.fetch_snapshot()
            results = evaluate_all(quotes, config)
            reporter.render(
                quotes=quotes,
                results=results,
                error_counts=client.error_counts,
                alert_threshold_pct=config.alert_threshold_pct,
                fee_summary=fee_summary,
                assumptions_summary=assumptions_summary,
            )

            elapsed = time.monotonic() - started
            sleep_s = max(0.0, args.poll_interval - elapsed)
            await asyncio.sleep(sleep_s)
    finally:
        await client.close()


def main() -> None:
    args = parse_args()
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(run_monitor(args))


if __name__ == "__main__":
    main()
