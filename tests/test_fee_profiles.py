from fee_profiles import resolve_binance_fees, resolve_bitopro_fees


def test_binance_vip9_with_bnb_discount() -> None:
    tier = resolve_binance_fees(9, use_bnb_discount=True)
    assert round(tier.maker_fee, 7) == 0.0000825
    assert round(tier.taker_fee, 7) == 0.0001725


def test_bitopro_vip6_with_bito_discount() -> None:
    tier = resolve_bitopro_fees(6, use_bito_discount=True)
    assert tier.maker_fee == 0.0001
    assert tier.taker_fee == 0.00036


def test_bitopro_vip6_without_discount() -> None:
    tier = resolve_bitopro_fees(6, use_bito_discount=False)
    assert tier.maker_fee == 0.000125
    assert tier.taker_fee == 0.00045
