from __future__ import annotations

import argparse

from fee_profiles import BINANCE_SPOT_VIP_TIERS, BITOPRO_SPOT_VIP_TIERS


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="CryptoSpreadScanner: real-time Binance -> BitoPro spread monitor (multi-symbol, USDT-denominated)."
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
    parser.add_argument("--slippage-model", choices=["fixed", "orderbook"], default="fixed")
    parser.add_argument("--slippage-bps", type=float, default=2.0)
    parser.add_argument("--orderbook-depth", type=int, default=20)
    parser.add_argument(
        "--symbols",
        type=str,
        default="ADA,BTC,ETH,SOL,XRP,DOGE,TRX,LINK,AVAX,DOT",
        help="Comma-separated base symbols to monitor. Example: ADA,BTC,ETH",
    )
    parser.add_argument("--top-n", type=int, default=0, help="Show top N ranked rows (0 means show all).")
    parser.add_argument("--max-timestamp-diff-ms", type=int, default=1500)
    parser.add_argument("--sync-timestamp-source", choices=["received", "exchange"], default="received")
    parser.add_argument("--retries", type=int, default=2)
    parser.add_argument("--retry-delay-sec", type=float, default=0.2)
    parser.add_argument("--timeout-ms", type=int, default=10000)
    parser.add_argument("--skip-fee-check", action="store_true")
    parser.add_argument("--no-color", action="store_true")
    return parser.parse_args()
