from __future__ import annotations

import datetime as dt
from typing import Dict

from pricing_engine import Quote, StrategyResult


class UiReporter:
    GREEN = "\033[92m"
    RED = "\033[91m"
    YELLOW = "\033[93m"
    RESET = "\033[0m"

    def __init__(self, *, enable_color: bool = True) -> None:
        self._enable_color = enable_color

    def render(
        self,
        *,
        quotes: Dict[str, Quote],
        results: Dict[str, StrategyResult],
        error_counts: Dict[str, int],
        alert_threshold_pct: float,
        fee_summary: str = "",
    ) -> None:
        print("\033[2J\033[H", end="")

        now = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"CCXT Binance -> BitoPro Premium Monitor | {now}")
        print(f"Alert threshold: {alert_threshold_pct:.3f}%")
        if fee_summary:
            print(f"Fee profile: {fee_summary}")
        print()

        self._render_quotes(quotes, error_counts)
        print()
        self._render_results(results)

        if any(r.alert for r in results.values()):
            print("\a", end="")

    def _render_quotes(self, quotes: Dict[str, Quote], error_counts: Dict[str, int]) -> None:
        print("Quotes")
        print("-" * 98)
        print(f"{'KEY':<24} {'BID':>14} {'ASK':>14} {'TS(ms)':>16} {'STALE':>8} {'ERR_CNT':>8}")
        print("-" * 98)

        for key in sorted(quotes.keys()):
            q = quotes[key]
            bid = f"{q.bid:.8f}" if q.bid is not None else "-"
            ask = f"{q.ask:.8f}" if q.ask is not None else "-"
            stale = "Y" if q.stale else "N"
            err_cnt = error_counts.get(key, 0)
            print(f"{key:<24} {bid:>14} {ask:>14} {q.timestamp_ms:>16} {stale:>8} {err_cnt:>8}")

    def _render_results(self, results: Dict[str, StrategyResult]) -> None:
        print("Strategy Results")
        print("-" * 110)
        print(
            f"{'STRATEGY':<12} {'STATUS':<12} {'COST(TWD)':>14} {'REV(TWD)':>14} "
            f"{'NET(TWD)':>14} {'NET(%)':>10} {'ALERT':>8}"
        )
        print("-" * 110)

        for key in sorted(results.keys()):
            r = results[key]
            status = r.status
            net_pct_str = f"{r.net_profit_pct:>9.4f}"

            if self._enable_color:
                if r.status == "ok":
                    status = self._color(status, self.GREEN)
                elif r.status in {"stale", "out_of_sync"}:
                    status = self._color(status, self.YELLOW)
                else:
                    status = self._color(status, self.RED)

                if r.net_profit_pct >= 0:
                    net_pct_str = self._color(net_pct_str, self.GREEN)
                else:
                    net_pct_str = self._color(net_pct_str, self.RED)

            print(
                f"{r.name:<12} {status:<12} {r.cost_twd:>14.4f} {r.revenue_twd:>14.4f} "
                f"{r.net_profit_twd:>14.4f} {net_pct_str:>10} {str(r.alert):>8}"
            )
            if r.reason:
                print(f"  reason: {r.reason}")

    def _color(self, text: str, code: str) -> str:
        if not self._enable_color:
            return text
        return f"{code}{text}{self.RESET}"
