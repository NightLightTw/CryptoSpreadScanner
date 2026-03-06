from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Dict, List

from fee_profiles import BINANCE_SPOT_VIP_TIERS, BITOPRO_SPOT_VIP_TIERS

BINANCE_FEE_URL = "https://www.binance.com/en/fee/trading"
BITOPRO_FEES_API = "https://www.bitopro.com/ns-api/v3/provisioning/limitations-and-fees"


@dataclass(frozen=True)
class FeeCheckResult:
    exchange: str
    status: str  # ok | drift | warning | error
    detail: str


def run_startup_fee_checks(timeout_sec: float = 8.0) -> List[FeeCheckResult]:
    return [
        _check_bitopro(timeout_sec),
        _check_binance(timeout_sec),
    ]


def _check_bitopro(timeout_sec: float) -> FeeCheckResult:
    req = urllib.request.Request(
        BITOPRO_FEES_API,
        headers={
            "accept": "application/json, text/plain, */*",
            "user-agent": "Mozilla/5.0",
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            payload = resp.read().decode("utf-8")
        data = json.loads(payload)
    except Exception as exc:  # noqa: BLE001
        return FeeCheckResult("BitoPro", "error", f"failed to fetch official fee API: {exc}")

    remote_rows = data.get("tradingFeeRate")
    if not isinstance(remote_rows, list):
        return FeeCheckResult("BitoPro", "error", "unexpected API payload: missing tradingFeeRate")

    remote_map: Dict[int, Dict[str, float]] = {}
    for row in remote_rows:
        try:
            rank = int(row["rank"])
            remote_map[rank] = {
                "maker": float(row["makerFee"]),
                "taker": float(row["takerFee"]),
                "maker_discount": float(row["makerBitoFee"]),
                "taker_discount": float(row["takerBitoFee"]),
            }
        except Exception:  # noqa: BLE001
            continue

    mismatches: List[str] = []
    for rank, local in sorted(BITOPRO_SPOT_VIP_TIERS.items()):
        remote = remote_map.get(rank)
        if remote is None:
            mismatches.append(f"VIP{rank} missing in remote API")
            continue

        if not _fee_equal(local.maker_fee, remote["maker"]):
            mismatches.append(f"VIP{rank} maker local={local.maker_fee} remote={remote['maker']}")
        if not _fee_equal(local.taker_fee, remote["taker"]):
            mismatches.append(f"VIP{rank} taker local={local.taker_fee} remote={remote['taker']}")

        local_maker_disc = local.maker_discount_fee if local.maker_discount_fee is not None else local.maker_fee * 0.8
        local_taker_disc = local.taker_discount_fee if local.taker_discount_fee is not None else local.taker_fee * 0.8

        if not _fee_equal(local_maker_disc, remote["maker_discount"]):
            mismatches.append(
                f"VIP{rank} maker_discount local={local_maker_disc} remote={remote['maker_discount']}"
            )
        if not _fee_equal(local_taker_disc, remote["taker_discount"]):
            mismatches.append(
                f"VIP{rank} taker_discount local={local_taker_disc} remote={remote['taker_discount']}"
            )

    if mismatches:
        return FeeCheckResult("BitoPro", "drift", "; ".join(mismatches[:5]))

    return FeeCheckResult("BitoPro", "ok", "local VIP table matches official v3 provisioning endpoint")


def _check_binance(timeout_sec: float) -> FeeCheckResult:
    req = urllib.request.Request(
        BINANCE_FEE_URL,
        headers={
            "accept": "text/html,application/xhtml+xml",
            "user-agent": "Mozilla/5.0",
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            status_code = resp.getcode()
            body = resp.read(512).decode("utf-8", errors="ignore")
    except urllib.error.HTTPError as exc:
        return FeeCheckResult("Binance", "warning", f"official fee page unreachable (HTTP {exc.code}); using local table")
    except Exception as exc:  # noqa: BLE001
        return FeeCheckResult("Binance", "warning", f"official fee page unreachable ({exc}); using local table")

    # Binance often blocks non-browser traffic with WAF challenge status codes.
    if status_code != 200:
        return FeeCheckResult(
            "Binance",
            "warning",
            f"official fee page returned HTTP {status_code}; using local table",
        )

    if "VIP" not in body and "fee" not in body.lower():
        return FeeCheckResult("Binance", "warning", "fee page content not parseable; using local table")

    # Full tier auto-parsing is unreliable due anti-bot protection; keep local list and verify reachability only.
    return FeeCheckResult(
        "Binance",
        "ok",
        f"official fee page reachable; local VIP table loaded ({len(BINANCE_SPOT_VIP_TIERS)} tiers)",
    )


def _fee_equal(a: float, b: float, eps: float = 1e-12) -> bool:
    return abs(a - b) <= eps
