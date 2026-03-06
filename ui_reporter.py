from __future__ import annotations

import datetime as dt
from typing import Dict

from pricing_engine import Quote, StrategyResult


class UiReporter:
    GREEN = "\033[92m"
    RED = "\033[91m"
    YELLOW = "\033[93m"
    RESET = "\033[0m"

    def __init__(self, *, enable_color: bool = True, top_n: int = 0) -> None:
        self._enable_color = enable_color
        self._top_n = top_n

    def render(
        self,
        *,
        quotes: Dict[str, Quote],
        results: Dict[str, StrategyResult],
        error_counts: Dict[str, int],
        alert_threshold_pct: float,
        fee_summary: str = "",
        assumptions_summary: str = "",
    ) -> None:
        print("\033[2J\033[H", end="")

        now = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"CCXT Binance -> BitoPro Premium Monitor | {now}")
        print(f"Alert threshold: {alert_threshold_pct:.3f}%")
        if fee_summary:
            print(f"Fee profile: {fee_summary}")
        if assumptions_summary:
            print(f"Assumptions: {assumptions_summary}")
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
        print("Columns: ranked by NET(%) desc | EDGE=REV-COST, FEES=buy_fee+sell_fee, SLIP=slippage deduction")
        print("-" * 160)
        print(
            f"{'RANK':>4} {'STRATEGY':<16} {'STATUS':<12} {'COST(USDT)':>12} {'REV(USDT)':>12} "
            f"{'EDGE(USDT)':>12} {'FEES(USDT)':>12} {'SLIP(USDT)':>12} "
            f"{'NET(USDT)':>12} {'NET(%)':>10} {'ALERT':>8}"
        )
        print("-" * 160)

        ordered = sorted(
            results.values(),
            key=lambda r: (
                0 if r.status == "ok" else 1,
                -r.net_profit_pct,
                r.name,
            ),
        )
        if self._top_n > 0:
            ordered = ordered[: self._top_n]

        for idx, r in enumerate(ordered, start=1):
            status_cell = f"{r.status:<12}"
            net_pct_cell = f"{r.net_profit_pct:>10.4f}"
            fees_total = r.buy_fee_twd + r.sell_fee_twd

            if self._enable_color:
                if r.status == "ok":
                    status_cell = self._color(status_cell, self.GREEN)
                elif r.status in {"stale", "out_of_sync"}:
                    status_cell = self._color(status_cell, self.YELLOW)
                else:
                    status_cell = self._color(status_cell, self.RED)

                if r.net_profit_pct >= 0:
                    net_pct_cell = self._color(net_pct_cell, self.GREEN)
                else:
                    net_pct_cell = self._color(net_pct_cell, self.RED)

            print(
                f"{idx:>4} {r.name:<16} {status_cell} {r.cost_twd:>12.4f} {r.revenue_twd:>12.4f} "
                f"{r.gross_edge_twd:>12.4f} {fees_total:>12.4f} {r.slippage_twd:>12.4f} "
                f"{r.net_profit_twd:>12.4f} {net_pct_cell} {str(r.alert):>8}"
            )
            print(
                f"  breakdown: buy_fee={r.buy_fee_twd:.4f} sell_fee={r.sell_fee_twd:.4f} "
                f"formula: net=edge-fees-slip"
            )
            if r.reason:
                print(f"  reason: {r.reason}")

    def _color(self, text: str, code: str) -> str:
        if not self._enable_color:
            return text
        return f"{code}{text}{self.RESET}"
