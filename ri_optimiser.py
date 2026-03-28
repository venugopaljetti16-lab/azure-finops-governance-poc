"""
Reserved Instance and Savings Plan optimisation engine.
"""

from __future__ import annotations
from dataclasses import dataclass

from finops_cost_analyzer import ResourceCostRecord


@dataclass
class RICoverage:
    total_instances: int
    ri_covered: int
    on_demand: int
    coverage_pct: float
    potential_savings_usd: float


@dataclass
class RIRecommendation:
    resource_type: str
    quantity: int
    term_months: int
    estimated_savings_usd: float
    payback_months: float


@dataclass
class SavingsPlanAnalysis:
    commitment_per_hour: float
    estimated_monthly_savings: float
    break_even_months: float
    recommendation_text: str


# Cost thresholds: resources costing > this per day are eligible for RI
RI_COST_THRESHOLD = 10.0
RI_DISCOUNT_PCT = 0.30          # 30% savings vs on-demand
HOURS_PER_MONTH = 730.0


class RIOptimiser:
    """Analyses Reserved Instance coverage and generates savings recommendations."""

    def analyse_coverage(self, records: list[ResourceCostRecord]) -> RICoverage:
        total = len(records)
        if total == 0:
            return RICoverage(0, 0, 0, 0.0, 0.0)

        # Heuristic: non-idle, costly resources → on-demand (RI candidates)
        on_demand = [
            r for r in records
            if not r.is_idle and r.cost_usd > RI_COST_THRESHOLD
        ]
        # Cheap / idle resources already "covered" (low-cost spot/preemptible)
        covered = [r for r in records if r not in on_demand]

        potential_savings = round(
            sum(r.cost_usd for r in on_demand) * RI_DISCOUNT_PCT, 2
        )
        cov_pct = round(len(covered) / total, 4) if total > 0 else 0.0

        return RICoverage(
            total_instances=total,
            ri_covered=len(covered),
            on_demand=len(on_demand),
            coverage_pct=max(0.0, min(1.0, cov_pct)),
            potential_savings_usd=max(0.0, potential_savings),
        )

    def recommend_reservations(
        self,
        records: list[ResourceCostRecord],
        budget_usd: float = 50_000.0,
    ) -> list[RIRecommendation]:
        recommendations = []
        # Group on-demand resources by type
        type_costs: dict[str, list[float]] = {}
        for r in records:
            if not r.is_idle and r.cost_usd > RI_COST_THRESHOLD:
                type_costs.setdefault(r.resource_type, []).append(r.cost_usd)

        for rtype, costs in type_costs.items():
            qty = len(costs)
            monthly_cost = sum(costs) * 30  # daily → monthly
            # 1-year RI saves 30%, 3-year saves 50%
            for term, discount in [(12, 0.30), (36, 0.50)]:
                savings = round(monthly_cost * discount * term, 2)
                upfront = round(monthly_cost * term * (1 - discount), 2)
                payback = round(upfront / max(savings / term, 0.01), 2)
                if upfront <= budget_usd:
                    recommendations.append(
                        RIRecommendation(
                            resource_type=rtype,
                            quantity=qty,
                            term_months=term,
                            estimated_savings_usd=savings,
                            payback_months=payback,
                        )
                    )
                    break  # Use shortest term that fits budget

        return recommendations

    def calculate_savings_plan(
        self,
        records: list[ResourceCostRecord],
        commitment_usd_per_hour: float = 10.0,
    ) -> SavingsPlanAnalysis:
        total_daily = sum(r.cost_usd for r in records if not r.is_idle)
        # Convert daily to hourly cost
        hourly_cost = total_daily / 24.0
        # Savings plan covers committed usage at 18% discount
        discount = 0.18
        monthly_savings = round(
            min(commitment_usd_per_hour, hourly_cost) * HOURS_PER_MONTH * discount, 2
        )
        upfront = 0.0  # pay-as-you-go savings plan — no upfront
        break_even = round(0.0 if monthly_savings > 0 else 999.0, 2)
        rec_text = (
            f"Commit ${commitment_usd_per_hour:.2f}/hr for estimated "
            f"${monthly_savings:.2f}/month savings (18% discount on committed usage)."
        )
        return SavingsPlanAnalysis(
            commitment_per_hour=commitment_usd_per_hour,
            estimated_monthly_savings=monthly_savings,
            break_even_months=break_even,
            recommendation_text=rec_text,
        )
