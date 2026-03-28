"""
Budget alerting, tagging policy enforcement, and FinOps maturity scoring.
"""

from __future__ import annotations
from dataclasses import dataclass

from finops_cost_analyzer import ResourceCostRecord, TagComplianceChecker
from ri_optimiser import RICoverage


@dataclass
class BudgetAlertResult:
    total_spend: float
    budget_usd: float
    utilisation_pct: float
    alert_level: str        # "OK", "WARNING", "CRITICAL"
    recommendations: list


@dataclass
class PolicyEvalResult:
    policy_name: str
    passed: bool
    compliance_pct: float
    violations: list        # resource_ids missing required tags


@dataclass
class MaturityScore:
    score: float            # 0.0–1.0
    level: str              # "Crawl", "Walk", "Run"
    factors: list           # description strings


class BudgetGovernance:
    """FinOps budget alerting, policy enforcement, and maturity scoring."""

    def check_budget_alerts(
        self,
        records: list[ResourceCostRecord],
        budget_usd: float = 10_000.0,
    ) -> BudgetAlertResult:
        total = round(sum(r.cost_usd for r in records), 4)
        util_pct = round(total / budget_usd, 4) if budget_usd > 0 else 0.0
        util_pct = max(0.0, min(1.0, util_pct))

        if util_pct < 0.70:
            level = "OK"
            recs = ["Budget utilisation within healthy range."]
        elif util_pct < 0.90:
            level = "WARNING"
            recs = [
                "Budget utilisation approaching threshold — review idle resources.",
                "Consider applying Reserved Instances to reduce on-demand spend.",
            ]
        else:
            level = "CRITICAL"
            recs = [
                "Budget critically exceeded — immediate cost review required.",
                "Decommission idle resources to reduce spend.",
                "Escalate to finance and engineering leadership.",
            ]

        return BudgetAlertResult(
            total_spend=total,
            budget_usd=budget_usd,
            utilisation_pct=util_pct,
            alert_level=level,
            recommendations=recs,
        )

    def evaluate_tagging_policy(
        self, records: list[ResourceCostRecord]
    ) -> PolicyEvalResult:
        checker = TagComplianceChecker()
        report = checker.check_compliance(records)
        return PolicyEvalResult(
            policy_name="RequiredTagsPolicy",
            passed=report.compliance_pct >= 0.80,
            compliance_pct=report.compliance_pct,
            violations=report.missing_required_tags,
        )

    def finops_maturity_score(
        self,
        coverage_report: RICoverage,
        compliance_report,
        budget_alert: BudgetAlertResult,
    ) -> MaturityScore:
        factors = []
        score_components = []

        # Component 1: RI coverage (0–0.35)
        ri_score = coverage_report.coverage_pct * 0.35
        score_components.append(ri_score)
        factors.append(
            f"RI coverage: {coverage_report.coverage_pct:.0%} ({ri_score:.2f}/0.35)"
        )

        # Component 2: Tagging compliance (0–0.35)
        tag_score = compliance_report.compliance_pct * 0.35
        score_components.append(tag_score)
        factors.append(
            f"Tag compliance: {compliance_report.compliance_pct:.0%} ({tag_score:.2f}/0.35)"
        )

        # Component 3: Budget health (0–0.30)
        # OK=0.30, WARNING=0.15, CRITICAL=0.05
        budget_score = {"OK": 0.30, "WARNING": 0.15, "CRITICAL": 0.05}.get(
            budget_alert.alert_level, 0.05
        )
        score_components.append(budget_score)
        factors.append(
            f"Budget health: {budget_alert.alert_level} ({budget_score:.2f}/0.30)"
        )

        total = round(sum(score_components), 4)
        total = max(0.0, min(1.0, total))

        if total < 0.40:
            level = "Crawl"
        elif total < 0.70:
            level = "Walk"
        else:
            level = "Run"

        return MaturityScore(score=total, level=level, factors=factors)
