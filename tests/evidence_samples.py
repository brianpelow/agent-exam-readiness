"""One complete record of every kind. Tests damage one thing at a time."""

from __future__ import annotations

COMMON = {
    "date": "2026-10-01",
    "performed_by": "Operational Risk",
    "source": "https://example.com/evidence",
}

FIELDS: dict[str, dict] = {
    "purpose_statement": {
        "permitted_uses": ["Release screened payments"],
        "prohibited_actions": ["Change payee details"],
        "escalation_trigger": "Any payment over the daily limit",
    },
    "risk_assessment": {"assessed_tier": 1, "rationale": "Moves money and cannot be undone"},
    "oversight_review": {
        "reviewer_role": "Payment supervisor",
        "can_stop_system": True,
        "overrides_logged": True,
    },
    "approval": {"approved_by": "Model Risk Committee", "approved": True},
    "validation": {"result": "pass", "repeated_runs": 20},
    "data_review": {"data_sources": ["Payment queue"], "access_reviewed": True},
    "privacy_review": {"retention_days": 90, "vendor_training_blocked": True},
    "compliance_review": {"obligations": ["Sanctions screening"], "outputs_tested": True},
    "vendor_review": {
        "provider": "Example Vendor",
        "incident_notice_hours": 24,
        "change_notice_days": 30,
    },
    "shutdown_test": {"result": "pass", "seconds_to_stop": 12},
    "fallback_test": {"result": "pass", "fallback": "Manual release desk"},
    "security_test": {
        "result": "pass",
        "threats_tested": ["prompt_injection", "excessive_permissions"],
    },
    "monitoring_review": {
        "measures": ["Error rate"],
        "alert_threshold": "Over 0.5 percent",
        "breaches_escalated": True,
    },
    "adversarial_test": {"result": "pass", "cases_run": 200},
    "decision_rebuild": {"decisions_sampled": 25, "decisions_rebuilt": 25},
    "internal_audit": {"independent_of_builders": True, "overdue_findings": 0},
    "management_report": {"reported_to": "Risk Committee", "matches_inventory": True},
}


def record(kind: str, **changes: object) -> dict:
    """A complete record. A change of None removes the field."""
    data = {"kind": kind} | COMMON | FIELDS[kind] | changes
    return {name: value for name, value in data.items() if value is not None}


def every_record(**changes: object) -> list[dict]:
    return [record(kind, **changes) for kind in FIELDS]
