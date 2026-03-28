"""
Chargeback / showback modelling engine.
"""

from __future__ import annotations
from dataclasses import dataclass

from finops_cost_analyzer import ResourceCostRecord


@dataclass
class ShowbackReport:
    period: str
    total_spend_usd: float
    by_cost_centre: dict
    by_team: dict
    by_environment: dict
    unallocated_pct: float


class ChargebackEngine:
    """Allocates Azure cloud costs to cost centres and teams."""

    def allocate_costs(self, records: list[ResourceCostRecord]) -> dict[str, float]:
        """Returns cost_centre → total USD spent."""
        allocation: dict[str, float] = {}
        for r in records:
            cc = r.tags.get("cost_centre", "unallocated").strip() or "unallocated"
            allocation[cc] = round(allocation.get(cc, 0.0) + r.cost_usd, 4)
        return allocation

    def generate_showback_report(
        self, records: list[ResourceCostRecord], period: str = "2026-03"
    ) -> ShowbackReport:
        total = round(sum(r.cost_usd for r in records), 4)
        by_cc: dict[str, float] = {}
        by_team: dict[str, float] = {}
        by_env: dict[str, float] = {}
        unallocated = 0

        for r in records:
            cc = r.tags.get("cost_centre", "").strip() or "unallocated"
            team = r.tags.get("team", "").strip() or "unallocated"
            env = r.tags.get("environment", "").strip() or "unallocated"

            if not r.tags.get("cost_centre", "").strip():
                unallocated += 1

            by_cc[cc] = round(by_cc.get(cc, 0.0) + r.cost_usd, 4)
            by_team[team] = round(by_team.get(team, 0.0) + r.cost_usd, 4)
            by_env[env] = round(by_env.get(env, 0.0) + r.cost_usd, 4)

        n = len(records)
        unallocated_pct = round(unallocated / n, 4) if n > 0 else 0.0
        unallocated_pct = max(0.0, min(1.0, unallocated_pct))

        return ShowbackReport(
            period=period,
            total_spend_usd=total,
            by_cost_centre=by_cc,
            by_team=by_team,
            by_environment=by_env,
            unallocated_pct=unallocated_pct,
        )

    def apply_chargeback(
        self, records: list[ResourceCostRecord], markup_pct: float = 0.05
    ) -> dict[str, float]:
        """Returns cost_centre → allocated_cost * (1 + markup)."""
        base = self.allocate_costs(records)
        return {
            cc: round(cost * (1 + markup_pct), 4)
            for cc, cost in base.items()
        }
