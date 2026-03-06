# Runbook

## Start
```bash
cd /Users/zhangzizhong/Documents/bitopro_premium_monitor
source .venv/bin/activate
python main.py
```

## Common Checks
- If all quotes are invalid, verify network/DNS reachability.
- Check `ERR_CNT` for persistent failures.
- Confirm symbol availability by loading markets through ccxt.

## Recovery
- Restart process after network recovery.
- Increase `--timeout-ms` and `--retries` during unstable connectivity.
- Use smaller `--poll-interval` only when API stability allows.

## Pre-change Validation
```bash
source .venv/bin/activate
pytest -q
python -m py_compile main.py exchange_client.py pricing_engine.py ui_reporter.py
```
