# Azure FinOps Governance Platform POC

**Contract Role:** Azure FinOps Consultant — Opus Recruitment / Microsoft Partner
**Rate:** £450–500/day | Outside IR35 | UK Remote

## Overview

End-to-end Azure FinOps governance simulation demonstrating cloud cost optimisation,
Reserved Instance analysis, chargeback/showback modelling, and FinOps maturity assessment
— all applied to multi-subscription Azure environments.

## Components

### 1. Cost Analyser (`finops_cost_analyzer.py`)
- **AzureSubscriptionSimulator** — generates realistic Azure resource cost data (VMs, AKS, Storage)
- **TagComplianceChecker** — validates required tags (environment, cost_centre, team)
- **CostAnomalyDetector** — z-score anomaly detection for spend outliers
- **IdleResourceDetector** — identifies underutilised resources (<10% utilisation)

### 2. RI Optimiser (`ri_optimiser.py`)
- **RIOptimiser** — Reserved Instance coverage analysis, savings recommendations, Savings Plan modelling

### 3. Chargeback Engine (`chargeback_engine.py`)
- **ChargebackEngine** — cost allocation, showback reporting by cost centre/team/environment, chargeback with markup

### 4. Budget Governance (`budget_governance.py`)
- **BudgetGovernance** — budget alerting (OK/WARNING/CRITICAL thresholds), tagging policy enforcement, FinOps maturity scoring (Crawl/Walk/Run)

## Test Suite

37 tests covering all components.

```bash
pip install pytest
pytest test_finops_platform.py -v
```

## Architecture

```
Azure Subscriptions (VMs, AKS, Storage)
        │
        ▼
┌─────────────────────────┐
│  Cost Analysis           │  Tag compliance, anomaly detection, idle resources
│  (finops_cost_analyzer)  │
└──────────┬──────────────┘
           │
           ▼
┌─────────────────────────┐
│  RI Optimiser            │  Coverage analysis, savings recommendations
│  (ri_optimiser)          │
└──────────┬──────────────┘
           │
           ▼
┌─────────────────────────┐
│  Chargeback Engine       │  Cost allocation, showback reports, markup
│  (chargeback_engine)     │
└──────────┬──────────────┘
           │
           ▼
┌─────────────────────────┐
│  Budget Governance       │  Alerts, policy enforcement, FinOps maturity
│  (budget_governance)     │  Crawl → Walk → Run maturity model
└─────────────────────────┘
```

## Relevance to Role

| JD Requirement | Demonstrated |
|---|---|
| Azure Cost Management + Billing | `AzureSubscriptionSimulator`, anomaly detection |
| Reserved Instances / Savings Plans | `RIOptimiser`, coverage analysis, payback modelling |
| Chargeback/showback modelling | `ChargebackEngine`, cost allocation by CC/team/env |
| Budget alerting and governance | `BudgetGovernance`, OK/WARNING/CRITICAL thresholds |
| FinOps Framework maturity | Crawl/Walk/Run scoring engine |
| Python for cost automation | Pure Python, modular, fully tested |
| Tagging policy enforcement | `TagComplianceChecker`, `evaluate_tagging_policy` |
| Stakeholder cost reporting | Showback reports, executive-ready breakdowns |
