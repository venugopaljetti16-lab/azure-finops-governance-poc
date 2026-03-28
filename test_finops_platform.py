"""
Test suite for the Azure FinOps Governance Platform POC.
"""

import pytest

from finops_cost_analyzer import (
    AzureSubscriptionSimulator,
    CostAnomalyDetector,
    IdleResourceDetector,
    ResourceCostRecord,
    TagComplianceChecker,
)
from ri_optimiser import RIOptimiser
from chargeback_engine import ChargebackEngine
from budget_governance import BudgetGovernance


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def sim():
    return AzureSubscriptionSimulator(seed=42)


@pytest.fixture
def records(sim):
    return sim.generate_subscription_costs("sub-test-001", n=40)


@pytest.fixture
def all_compliant_records():
    return [
        ResourceCostRecord(
            resource_id=f"rg/vm-{i}",
            resource_type="VM",
            resource_group="rg-prod",
            cost_usd=50.0 + i,
            tags={"environment": "production", "cost_centre": "engineering", "team": "platform"},
            utilisation_pct=60.0,
            is_idle=False,
            created_date="2026-03-01",
        )
        for i in range(10)
    ]


@pytest.fixture
def no_tags_records():
    return [
        ResourceCostRecord(
            resource_id=f"rg/vm-notag-{i}",
            resource_type="VM",
            resource_group="rg-dev",
            cost_usd=20.0,
            tags={},
            utilisation_pct=80.0,
            is_idle=False,
            created_date="2026-03-01",
        )
        for i in range(5)
    ]


# ===========================================================================
# TestCostAnalyzer
# ===========================================================================

class TestCostAnalyzer:

    def test_generates_correct_number_of_records(self, sim):
        records = sim.generate_subscription_costs("sub-001", n=20)
        assert len(records) == 20

    def test_record_fields_present(self, records):
        r = records[0]
        assert r.resource_id
        assert r.resource_type in ("VM", "AKS", "Storage")
        assert r.resource_group
        assert r.cost_usd > 0
        assert isinstance(r.tags, dict)
        assert 0 <= r.utilisation_pct <= 100

    def test_idle_detection_marks_low_utilisation(self, sim):
        records = sim.generate_subscription_costs("sub-idle", n=50)
        for r in records:
            assert r.is_idle == (r.utilisation_pct < 10.0)

    def test_cost_bounded(self, records):
        for r in records:
            assert 0.0 < r.cost_usd < 500.0

    def test_deterministic_with_seed(self):
        s1 = AzureSubscriptionSimulator(seed=99)
        s2 = AzureSubscriptionSimulator(seed=99)
        r1 = s1.generate_subscription_costs("sub-x", n=10)
        r2 = s2.generate_subscription_costs("sub-x", n=10)
        for a, b in zip(r1, r2):
            assert a.cost_usd == b.cost_usd
            assert a.utilisation_pct == b.utilisation_pct

    def test_anomaly_detection_returns_high_z_scores(self, records):
        detector = CostAnomalyDetector()
        anomalies = detector.detect_anomalies(records)
        for a in anomalies:
            assert a.z_score > 2.0

    def test_anomaly_mean_and_std_positive(self, records):
        detector = CostAnomalyDetector()
        anomalies = detector.detect_anomalies(records)
        if anomalies:
            assert anomalies[0].mean_cost > 0
            assert anomalies[0].std_dev > 0

    def test_idle_detector_returns_subset(self, records):
        detector = IdleResourceDetector()
        idle = detector.detect_idle(records)
        assert all(r.utilisation_pct < 10.0 for r in idle)
        assert len(idle) <= len(records)


# ===========================================================================
# TestTagCompliance
# ===========================================================================

class TestTagCompliance:

    def test_all_required_fields_in_report(self, records):
        checker = TagComplianceChecker()
        report = checker.check_compliance(records)
        assert hasattr(report, "total_resources")
        assert hasattr(report, "compliant_count")
        assert hasattr(report, "missing_required_tags")
        assert hasattr(report, "compliance_pct")

    def test_missing_tags_detected(self, no_tags_records):
        checker = TagComplianceChecker()
        report = checker.check_compliance(no_tags_records)
        assert report.compliance_pct == 0.0
        assert len(report.missing_required_tags) == len(no_tags_records)

    def test_perfect_compliance(self, all_compliant_records):
        checker = TagComplianceChecker()
        report = checker.check_compliance(all_compliant_records)
        assert report.compliance_pct == 1.0
        assert report.compliant_count == len(all_compliant_records)

    def test_zero_compliance(self, no_tags_records):
        checker = TagComplianceChecker()
        report = checker.check_compliance(no_tags_records)
        assert report.compliance_pct == 0.0

    def test_compliance_pct_is_float(self, records):
        checker = TagComplianceChecker()
        report = checker.check_compliance(records)
        assert isinstance(report.compliance_pct, float)
        assert 0.0 <= report.compliance_pct <= 1.0


# ===========================================================================
# TestRIOptimiser
# ===========================================================================

class TestRIOptimiser:

    def test_coverage_pct_bounded(self, records):
        opt = RIOptimiser()
        cov = opt.analyse_coverage(records)
        assert 0.0 <= cov.coverage_pct <= 1.0

    def test_potential_savings_non_negative(self, records):
        opt = RIOptimiser()
        cov = opt.analyse_coverage(records)
        assert cov.potential_savings_usd >= 0.0

    def test_recommendations_returned(self, records):
        opt = RIOptimiser()
        recs = opt.recommend_reservations(records)
        assert isinstance(recs, list)

    def test_payback_months_positive(self, records):
        opt = RIOptimiser()
        recs = opt.recommend_reservations(records)
        for rec in recs:
            assert rec.payback_months > 0

    def test_savings_plan_commitment_positive(self, records):
        opt = RIOptimiser()
        sp = opt.calculate_savings_plan(records, commitment_usd_per_hour=15.0)
        assert sp.commitment_per_hour == 15.0

    def test_savings_plan_monthly_savings_non_negative(self, records):
        opt = RIOptimiser()
        sp = opt.calculate_savings_plan(records)
        assert sp.estimated_monthly_savings >= 0.0

    def test_ri_covered_plus_on_demand_equals_total(self, records):
        opt = RIOptimiser()
        cov = opt.analyse_coverage(records)
        assert cov.ri_covered + cov.on_demand == cov.total_instances

    def test_recommendation_text_non_empty(self, records):
        opt = RIOptimiser()
        sp = opt.calculate_savings_plan(records)
        assert len(sp.recommendation_text) > 10


# ===========================================================================
# TestChargebackEngine
# ===========================================================================

class TestChargebackEngine:

    def test_allocate_returns_dict(self, records):
        engine = ChargebackEngine()
        alloc = engine.allocate_costs(records)
        assert isinstance(alloc, dict)
        assert len(alloc) > 0

    def test_showback_total_matches_sum_of_by_cost_centre(self, records):
        engine = ChargebackEngine()
        report = engine.generate_showback_report(records)
        cc_total = round(sum(report.by_cost_centre.values()), 2)
        assert abs(cc_total - round(report.total_spend_usd, 2)) < 0.10

    def test_unallocated_pct_bounded(self, records):
        engine = ChargebackEngine()
        report = engine.generate_showback_report(records)
        assert 0.0 <= report.unallocated_pct <= 1.0

    def test_chargeback_with_markup_exceeds_original(self, all_compliant_records):
        engine = ChargebackEngine()
        base = engine.allocate_costs(all_compliant_records)
        charged = engine.apply_chargeback(all_compliant_records, markup_pct=0.10)
        for cc in base:
            if base[cc] > 0:
                assert charged[cc] > base[cc]

    def test_showback_period_non_empty(self, records):
        engine = ChargebackEngine()
        report = engine.generate_showback_report(records, period="2026-03")
        assert report.period == "2026-03"

    def test_showback_by_team_populated(self, records):
        engine = ChargebackEngine()
        report = engine.generate_showback_report(records)
        assert len(report.by_team) > 0


# ===========================================================================
# TestBudgetGovernance
# ===========================================================================

class TestBudgetGovernance:

    def _make_records_for_budget(self, total_cost: float, n: int = 10):
        cost_per = total_cost / n
        return [
            ResourceCostRecord(
                resource_id=f"rg/vm-{i}",
                resource_type="VM",
                resource_group="rg-prod",
                cost_usd=cost_per,
                tags={"environment": "production", "cost_centre": "eng", "team": "platform"},
                utilisation_pct=60.0,
                is_idle=False,
                created_date="2026-03-01",
            )
            for i in range(n)
        ]

    def test_alert_level_ok(self):
        gov = BudgetGovernance()
        records = self._make_records_for_budget(5000.0)
        result = gov.check_budget_alerts(records, budget_usd=10_000.0)
        assert result.alert_level == "OK"

    def test_alert_level_warning(self):
        gov = BudgetGovernance()
        records = self._make_records_for_budget(8000.0)
        result = gov.check_budget_alerts(records, budget_usd=10_000.0)
        assert result.alert_level == "WARNING"

    def test_alert_level_critical(self):
        gov = BudgetGovernance()
        records = self._make_records_for_budget(9500.0)
        result = gov.check_budget_alerts(records, budget_usd=10_000.0)
        assert result.alert_level == "CRITICAL"

    def test_utilisation_pct_bounded(self, records):
        gov = BudgetGovernance()
        result = gov.check_budget_alerts(records, budget_usd=50_000.0)
        assert 0.0 <= result.utilisation_pct <= 1.0

    def test_policy_passed_when_high_compliance(self, all_compliant_records):
        gov = BudgetGovernance()
        result = gov.evaluate_tagging_policy(all_compliant_records)
        assert result.passed is True
        assert result.policy_name == "RequiredTagsPolicy"

    def test_policy_failed_when_low_compliance(self, no_tags_records):
        gov = BudgetGovernance()
        result = gov.evaluate_tagging_policy(no_tags_records)
        assert result.passed is False

    def test_violations_list_populated(self, no_tags_records):
        gov = BudgetGovernance()
        result = gov.evaluate_tagging_policy(no_tags_records)
        assert len(result.violations) > 0

    def test_maturity_score_bounded(self, records):
        gov = BudgetGovernance()
        opt = RIOptimiser()
        checker = TagComplianceChecker()
        cov = opt.analyse_coverage(records)
        comp = checker.check_compliance(records)
        budget = gov.check_budget_alerts(records)
        mat = gov.finops_maturity_score(cov, comp, budget)
        assert 0.0 <= mat.score <= 1.0

    def test_maturity_level_matches_score(self, records):
        gov = BudgetGovernance()
        opt = RIOptimiser()
        checker = TagComplianceChecker()
        cov = opt.analyse_coverage(records)
        comp = checker.check_compliance(records)
        budget = gov.check_budget_alerts(records)
        mat = gov.finops_maturity_score(cov, comp, budget)
        if mat.score < 0.40:
            assert mat.level == "Crawl"
        elif mat.score < 0.70:
            assert mat.level == "Walk"
        else:
            assert mat.level == "Run"

    def test_maturity_factors_non_empty(self, records):
        gov = BudgetGovernance()
        opt = RIOptimiser()
        checker = TagComplianceChecker()
        cov = opt.analyse_coverage(records)
        comp = checker.check_compliance(records)
        budget = gov.check_budget_alerts(records)
        mat = gov.finops_maturity_score(cov, comp, budget)
        assert len(mat.factors) >= 3
