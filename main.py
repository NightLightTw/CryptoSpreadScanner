from __future__ import annotations

import argparse
import asyncio
import contextlib
import time
from datetime import datetime

from exchange_client import ExchangeClient
from fee_profiles import (
    BINANCE_SPOT_VIP_TIERS,
    BITOPRO_SPOT_VIP_TIERS,
    resolve_binance_fees,
    resolve_bitopro_fees,
)
from fee_table_checker import run_startup_fee_checks
from pricing_engine import MonitorConfig, evaluate_all
from ui_reporter import UiReporter


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Real-time Binance -> BitoPro premium monitor (ADA + USDT)."
    )
    parser.add_argument("--poll-interval", type=float, default=1.0)
    parser.add_argument("--alert-threshold", type=float, default=0.2)
    parser.add_argument("--trade-size-usdt", type=float, default=1000.0)
    # Legacy override: if provided, both maker/taker fees on that exchange use this value.
    parser.add_argument("--fee-binance", type=float, default=None)
    parser.add_argument("--fee-bitopro", type=float, default=None)
    parser.add_argument("--binance-vip", type=int, choices=sorted(BINANCE_SPOT_VIP_TIERS.keys()), default=None)
    parser.add_argument("--bitopro-vip", type=int, choices=sorted(BITOPRO_SPOT_VIP_TIERS.keys()), default=None)
    parser.add_argument("--binance-maker-fee", type=float, default=0.001)
    parser.add_argument("--binance-taker-fee", type=float, default=0.001)
    parser.add_argument("--bitopro-maker-fee", type=float, default=0.001)
    parser.add_argument("--bitopro-taker-fee", type=float, default=0.002)
    parser.add_argument("--use-bnb-discount", action="store_true")
    parser.add_argument("--use-bito-discount", action="store_true")
    parser.add_argument("--slippage-bps", type=float, default=2.0)
    parser.add_argument("--max-timestamp-diff-ms", type=int, default=1500)
    parser.add_argument("--sync-timestamp-source", choices=["received", "exchange"], default="received")
    parser.add_argument("--retries", type=int, default=2)
    parser.add_argument("--retry-delay-sec", type=float, default=0.2)
    parser.add_argument("--timeout-ms", type=int, default=10000)
    parser.add_argument("--skip-fee-check", action="store_true")
    parser.add_argument("--no-color", action="store_true")
    return parser.parse_args()


async def run_monitor(args: argparse.Namespace) -> None:
    if not args.skip_fee_check:
        check_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{check_time}] Startup fee table checks")
        for result in run_startup_fee_checks():
            print(f"- {result.exchange}: {result.status.upper()} | {result.detail}")
        print()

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

    config = MonitorConfig(
        alert_threshold_pct=args.alert_threshold,
        trade_size_usdt=args.trade_size_usdt,
        slippage_bps=args.slippage_bps,
        max_timestamp_diff_ms=args.max_timestamp_diff_ms,
        sync_timestamp_source=args.sync_timestamp_source,
        binance_maker_fee=binance_maker_fee,
        binance_taker_fee=binance_taker_fee,
        bitopro_maker_fee=bitopro_maker_fee,
        bitopro_taker_fee=bitopro_taker_fee,
    )
    fee_summary = (
        f"Binance[{binance_profile}] maker/taker={config.binance_maker_fee*100:.3f}%/{config.binance_taker_fee*100:.3f}% | "
        f"BitoPro[{bitopro_profile}] maker/taker={config.bitopro_maker_fee*100:.3f}%/{config.bitopro_taker_fee*100:.3f}% | "
        f"sync_ts={config.sync_timestamp_source}"
    )

    client = ExchangeClient(
        retries=args.retries,
        retry_delay_sec=args.retry_delay_sec,
        timeout_ms=args.timeout_ms,
    )
    reporter = UiReporter(enable_color=not args.no_color)

    await client.init()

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
