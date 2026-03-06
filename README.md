# Binance -> BitoPro Premium Monitor

Real-time CLI monitor for Binance buy vs BitoPro sell profitability (ADA + USDT), based on `ccxt` and `asyncio`.

## Features

- 1-second polling by default (`--poll-interval` configurable)
- Two strategies:
  - `ADA`: Buy `ADA/USDT` on Binance, sell `ADA/TWD` on BitoPro
  - `USDT`: Binance benchmark `USDT/FDUSD` vs BitoPro `USDT/TWD`
- Includes fees + slippage in net profit calculation
- Stale quote / out-of-sync timestamp protection
- Terminal alert when net profit % exceeds threshold (`--alert-threshold`, default 0.2)

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run

```bash
python main.py
```

Example:

```bash
python main.py --poll-interval 1.0 --alert-threshold 0.2 --trade-size-usdt 1000 --slippage-bps 2
```

VIP example:

```bash
python main.py --binance-vip 9 --use-bnb-discount --bitopro-vip 6 --use-bito-discount
```

## CLI arguments

- `--poll-interval` (default: `1.0`)
- `--alert-threshold` (default: `0.2`, percent)
- `--trade-size-usdt` (default: `1000.0`)
- `--slippage-bps` (default: `2.0`)
- `--max-timestamp-diff-ms` (default: `1500`)
- `--sync-timestamp-source` (default: `received`, options: `received` or `exchange`)
- `--retries` (default: `2`)
- `--retry-delay-sec` (default: `0.2`)
- `--timeout-ms` (default: `10000`)
- `--skip-fee-check` (skip startup official fee table checks)
- `--no-color`
- `--binance-maker-fee` (default: `0.001`)
- `--binance-taker-fee` (default: `0.001`)
- `--bitopro-maker-fee` (default: `0.001`)
- `--bitopro-taker-fee` (default: `0.002`)
- `--binance-vip` (choices: `0..9`, auto-load Binance VIP tier)
- `--bitopro-vip` (choices: `0..6`, auto-load BitoPro VIP tier)
- `--use-bnb-discount` (apply 25% fee reduction on Binance fee settings)
- `--use-bito-discount` (apply 20% fee reduction on BitoPro fee settings)
- Legacy compatibility:
  - `--fee-binance` (if set, overrides both Binance maker+taker)
  - `--fee-bitopro` (if set, overrides both BitoPro maker+taker)

## Notes

- This tool is read-only and does not place orders.
- `USDT/FDUSD` is treated as a USD-peg approximation.
- If a quote request fails, the monitor keeps running and marks stale/error states.
- It calculates both fee scenarios simultaneously: `*_TAKER` and `*_MAKER`.
- Out-of-sync detection defaults to local receive timestamps (`received`) to reduce false positives caused by cross-exchange clock differences.
- VIP tiers are maintained in [fee_profiles.py](/Users/zhangzizhong/Documents/bitopro_premium_monitor/fee_profiles.py).
- BitoPro tier data source: [BitoPro public fees endpoint](https://www.bitopro.com/ns-api/v3/provisioning/limitations-and-fees).
- Binance tier data source: [Binance Trading Fee](https://www.binance.com/en/fee/trading) (manually maintained due anti-bot page protection).
- On each startup (unless `--skip-fee-check`), the monitor runs:
  - BitoPro: live API consistency check against local VIP table.
  - Binance: official fee page reachability check (full auto-parse may be blocked by anti-bot challenge).

## Tests

```bash
pytest -q
```

## Project Management

- Charter: `docs/project-charter.md`
- Architecture: `docs/architecture.md`
- Runbook: `docs/runbook.md`
- Roadmap: `management/roadmap.md`
- Backlog: `management/backlog.md`
- Current Sprint: `management/sprint-current.md`
- Decision Log: `management/decision-log.md`
- Risk Register: `management/risk-register.md`
- Task Template: `templates/task-template.md`
