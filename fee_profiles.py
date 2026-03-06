from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional


@dataclass(frozen=True)
class FeeTier:
    maker_fee: float
    taker_fee: float
    maker_discount_fee: Optional[float] = None
    taker_discount_fee: Optional[float] = None


# Binance spot VIP maker/taker (base, before BNB fee discount).
# Source: Binance Spot Trading Fee page (official schedule).
BINANCE_SPOT_VIP_TIERS: Dict[int, FeeTier] = {
    0: FeeTier(0.00100, 0.00100),
    1: FeeTier(0.00090, 0.00100),
    2: FeeTier(0.00080, 0.00100),
    3: FeeTier(0.00040, 0.00060),
    4: FeeTier(0.00040, 0.00052),
    5: FeeTier(0.00025, 0.00031),
    6: FeeTier(0.00020, 0.00029),
    7: FeeTier(0.00019, 0.00028),
    8: FeeTier(0.00016, 0.00025),
    9: FeeTier(0.00011, 0.00023),
}

# BitoPro VIP maker/taker.
# Source: https://www.bitopro.com/ns-api/v3/provisioning/limitations-and-fees
# maker_discount_fee/taker_discount_fee are BITO-as-fee discounted rates.
BITOPRO_SPOT_VIP_TIERS: Dict[int, FeeTier] = {
    0: FeeTier(0.00100, 0.00200, 0.00080, 0.00160),
    1: FeeTier(0.00090, 0.00180, 0.00072, 0.00144),
    2: FeeTier(0.00070, 0.00140, 0.00056, 0.00112),
    3: FeeTier(0.00060, 0.00120, 0.00048, 0.00096),
    4: FeeTier(0.000125, 0.00100, 0.00010, 0.00080),
    5: FeeTier(0.000125, 0.000875, 0.00010, 0.00070),
    6: FeeTier(0.000125, 0.00045, 0.00010, 0.00036),
}


def apply_discount(fee: float, discount_ratio: float) -> float:
    return fee * (1.0 - discount_ratio)


def resolve_binance_fees(vip: int, use_bnb_discount: bool) -> FeeTier:
    tier = BINANCE_SPOT_VIP_TIERS[vip]
    if use_bnb_discount:
        return FeeTier(
            maker_fee=apply_discount(tier.maker_fee, 0.25),
            taker_fee=apply_discount(tier.taker_fee, 0.25),
        )
    return tier


def resolve_bitopro_fees(vip: int, use_bito_discount: bool) -> FeeTier:
    tier = BITOPRO_SPOT_VIP_TIERS[vip]
    if use_bito_discount:
        if tier.maker_discount_fee is not None and tier.taker_discount_fee is not None:
            return FeeTier(maker_fee=tier.maker_discount_fee, taker_fee=tier.taker_discount_fee)
        return FeeTier(
            maker_fee=apply_discount(tier.maker_fee, 0.20),
            taker_fee=apply_discount(tier.taker_fee, 0.20),
        )
    return FeeTier(maker_fee=tier.maker_fee, taker_fee=tier.taker_fee)
