"""
Azure FinOps Cost Analyser — subscription cost analysis, tag compliance,
anomaly detection, and idle resource identification.
"""

from __future__ import annotations
import random
from dataclasses import dataclass, field
from typing import Optional


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

@dataclass
class ResourceCostRecord:
    resource_id: str
    resource_type: str          # "VM", "AKS", "Storage"
    resource_group: str
    cost_usd: float
    tags: dict
    utilisation_pct: float      # 0–100
    is_idle: bool
    created_date: str           # ISO date string


@dataclass
class ComplianceReport:
    total_resources: int
    compliant_count: int
    missing_required_tags: list
    compliance_pct: float


@dataclass
class CostAnomaly:
    resource_id: str
    cost_usd: float
    mean_cost: float
    std_dev: float
    z_score: float


# ---------------------------------------------------------------------------
# AzureSubscriptionSimulator
# ---------------------------------------------------------------------------

class AzureSubscriptionSimulator:
    """Generates deterministic Azure resource cost records for a subscription."""

    RESOURCE_TYPES = ["VM", "AKS", "Storage"]
    ENVIRONMENTS = ["production", "staging", "development"]
    COST_CENTRES = ["engineering", "data-platform", "finance", "marketing", ""]
    TEAMS = ["platform", "backend", "data", "devops", ""]

    def __init__(self, seed: int = 42):
        self._seed = seed

    def generate_subscription_costs(
        self, sub_id: str, n: int = 30
    ) -> list[ResourceCostRecord]:
        rng = random.Random(self._seed + hash(sub_id) % 10_000)
        records = []
        for i in range(n):
            rtype = rng.choice(self.RESOURCE_TYPES)
            utilisation = round(rng.uniform(0.5, 100.0), 1)
            is_idle = utilisation < 10.0
            # Cost varies by type and utilisation
            base = {"VM": 50.0, "AKS": 120.0, "Storage": 15.0}[rtype]
            cost = round(rng.uniform(base * 0.1, base * 3.5), 2)
            tags = {
                "environment": rng.choice(self.ENVIRONMENTS),
                "cost_centre": rng.choice(self.COST_CENTRES),
                "team": rng.choice(self.TEAMS),
            }
            records.append(
                ResourceCostRecord(
                    resource_id=f"{sub_id}/{rtype.lower()}-{i:03d}",
                    resource_type=rtype,
                    resource_group=f"rg-{rng.choice(['prod','dev','staging'])}-{i % 5}",
                    cost_usd=cost,
                    tags=tags,
                    utilisation_pct=utilisation,
                    is_idle=is_idle,
                    created_date=f"2026-0{rng.randint(1,3)}-{rng.randint(1,28):02d}",
                )
            )
        return records


# ---------------------------------------------------------------------------
# TagComplianceChecker
# ---------------------------------------------------------------------------

REQUIRED_TAGS = {"environment", "cost_centre", "team"}


class TagComplianceChecker:
    """Checks Azure resource tagging compliance against required tag keys."""

    def check_compliance(self, records: list[ResourceCostRecord]) -> ComplianceReport:
        total = len(records)
        if total == 0:
            return ComplianceReport(
                total_resources=0,
                compliant_count=0,
                missing_required_tags=[],
                compliance_pct=0.0,
            )
        compliant = 0
        missing = []
        for r in records:
            has_all = all(
                r.tags.get(t, "").strip() != "" for t in REQUIRED_TAGS
            )
            if has_all:
                compliant += 1
            else:
                missing.append(r.resource_id)
        return ComplianceReport(
            total_resources=total,
            compliant_count=compliant,
            missing_required_tags=missing,
            compliance_pct=round(compliant / total, 4),
        )


# ---------------------------------------------------------------------------
# CostAnomalyDetector
# ---------------------------------------------------------------------------

class CostAnomalyDetector:
    """Detects spend anomalies using z-score analysis."""

    def detect_anomalies(
        self, records: list[ResourceCostRecord], threshold: float = 2.0
    ) -> list[CostAnomaly]:
        if not records:
            return []
        costs = [r.cost_usd for r in records]
        n = len(costs)
        mean = sum(costs) / n
        variance = sum((c - mean) ** 2 for c in costs) / n
        std_dev = variance ** 0.5
        if std_dev == 0:
            return []
        anomalies = []
        for r in records:
            z = (r.cost_usd - mean) / std_dev
            if z > threshold:
                anomalies.append(
                    CostAnomaly(
                        resource_id=r.resource_id,
                        cost_usd=r.cost_usd,
                        mean_cost=round(mean, 4),
                        std_dev=round(std_dev, 4),
                        z_score=round(z, 4),
                    )
                )
        return anomalies


# ---------------------------------------------------------------------------
# IdleResourceDetector
# ---------------------------------------------------------------------------

class IdleResourceDetector:
    """Identifies idle Azure resources (utilisation below threshold)."""

    def detect_idle(
        self, records: list[ResourceCostRecord], threshold: float = 10.0
    ) -> list[ResourceCostRecord]:
        return [r for r in records if r.utilisation_pct < threshold]
