"""The 16 components of the OCC framework and the evidence record asked for on each.

Component names, numbers and pillars follow OCC Bulletin 2026-54. The records,
their fields and what counts as a failure are this project's. The framework
publishes no evidence checklist.
"""

from __future__ import annotations

from dataclasses import dataclass

COUNT_LIMIT = 1_000_000_000


@dataclass(frozen=True)
class Text:
    """Free text."""

    name: str


@dataclass(frozen=True)
class Names:
    """A list of text.

    The record is thin without the entries in `must_include`. Entries in `also_named` are
    ones the framework names too: leaving them out is mentioned and is not a gap.
    """

    name: str
    must_include: tuple[str, ...] = ()
    also_named: tuple[str, ...] = ()


@dataclass(frozen=True)
class Confirmed:
    """True or false. False means the control did not hold, and `failure` says how."""

    name: str
    failure: str
    vendor_only: bool = False


@dataclass(frozen=True)
class Result:
    """`pass` or `fail`."""

    name: str = "result"


@dataclass(frozen=True)
class Count:
    """A whole number. Below `least` the record is thin. Above `most` the control failed."""

    name: str
    least: int = 0
    most: int = COUNT_LIMIT


@dataclass(frozen=True)
class Tier:
    """A risk tier, 1 to 4."""

    name: str


Field = Text | Names | Confirmed | Result | Count | Tier


@dataclass(frozen=True)
class Evidence:
    kind: str
    title: str
    fields: tuple[Field, ...]


@dataclass(frozen=True)
class Component:
    id: str
    name: str
    pillars: tuple[str, ...]
    evidence: tuple[Evidence, ...]
    expected_at_tier_4: bool = False
    vendor_only: bool = False
    not_assessed: tuple[str, ...] = ()


COMPONENTS: tuple[Component, ...] = (
    Component(
        "2.1",
        "Defined purpose and permitted use",
        ("Purpose",),
        (
            Evidence(
                "purpose_statement",
                "Purpose statement",
                (Names("permitted_uses"), Names("prohibited_actions"), Text("escalation_trigger")),
            ),
        ),
        expected_at_tier_4=True,
    ),
    Component(
        "2.2",
        "Risk classification and criticality assessment",
        ("Risk",),
        (
            Evidence(
                "risk_assessment", "Risk assessment", (Tier("assessed_tier"), Text("rationale"))
            ),
        ),
        expected_at_tier_4=True,
    ),
    Component(
        "2.3",
        "Human-in-the-loop and human-on-the-loop controls",
        ("Control", "Oversight"),
        (
            Evidence(
                "oversight_review",
                "Human oversight review",
                (
                    Text("reviewer_role"),
                    Confirmed("can_stop_system", "the reviewer cannot stop the system"),
                    Confirmed("overrides_logged", "overrides are not logged"),
                ),
            ),
        ),
    ),
    Component(
        "2.4",
        "Governance and accountability",
        ("Oversight",),
        (
            Evidence(
                "approval",
                "Approval to operate",
                (Text("approved_by"), Confirmed("approved", "approval was refused")),
            ),
        ),
        expected_at_tier_4=True,
    ),
    Component(
        "2.5",
        "Model risk management extensions",
        ("Control",),
        (Evidence("validation", "Validation", (Result(), Count("repeated_runs", least=2))),),
    ),
    Component(
        "2.6",
        "Data governance",
        ("Control",),
        (
            Evidence(
                "data_review",
                "Data review",
                (
                    Names("data_sources"),
                    Confirmed("access_reviewed", "data access was not reviewed"),
                ),
            ),
        ),
        expected_at_tier_4=True,
    ),
    Component(
        "2.7",
        "Privacy",
        ("Control",),
        (
            Evidence(
                "privacy_review",
                "Privacy review",
                (
                    Count("retention_days"),
                    Confirmed(
                        "vendor_training_blocked",
                        "bank data can be used to train a vendor's model",
                        vendor_only=True,
                    ),
                ),
            ),
        ),
        expected_at_tier_4=True,
    ),
    Component(
        "2.8",
        "Compliance",
        ("Control",),
        (
            Evidence(
                "compliance_review",
                "Compliance review",
                (
                    Names("obligations"),
                    Confirmed("outputs_tested", "outputs were not tested against the obligations"),
                ),
            ),
        ),
    ),
    Component(
        "2.9",
        "Third-party and vendor risk",
        ("Assurance",),
        (
            Evidence(
                "vendor_review",
                "Vendor terms review",
                (Text("provider"), Count("incident_notice_hours"), Count("change_notice_days")),
            ),
        ),
        expected_at_tier_4=True,
        vendor_only=True,
    ),
    Component(
        "2.10",
        "Operational resilience",
        ("Resilience",),
        (
            Evidence("shutdown_test", "Shutdown test", (Result(), Count("seconds_to_stop"))),
            Evidence("fallback_test", "Fallback test", (Result(), Text("fallback"))),
        ),
    ),
    Component(
        "2.11",
        "Cybersecurity",
        ("Control", "Resilience"),
        (
            Evidence(
                "security_test",
                "Security test",
                (
                    Result(),
                    Names(
                        "threats_tested",
                        must_include=("prompt_injection", "excessive_permissions"),
                        also_named=("data_poisoning", "model_extraction", "data_leakage"),
                    ),
                ),
            ),
        ),
        expected_at_tier_4=True,
        not_assessed=("agent identity", "delegation", "signing"),
    ),
    Component(
        "2.12",
        "Performance monitoring",
        ("Oversight",),
        (
            Evidence(
                "monitoring_review",
                "Monitoring review",
                (
                    Names("measures"),
                    Text("alert_threshold"),
                    Confirmed("breaches_escalated", "a breach was not escalated"),
                ),
            ),
        ),
    ),
    Component(
        "2.13",
        "Testing",
        ("Assurance",),
        (
            Evidence(
                "adversarial_test", "Adversarial test", (Result(), Count("cases_run", least=1))
            ),
        ),
    ),
    Component(
        "2.14",
        "Documentation and auditability",
        ("Assurance",),
        (
            Evidence(
                "decision_rebuild",
                "Decision reconstruction test",
                (Count("decisions_sampled", least=1), Count("decisions_rebuilt")),
            ),
        ),
    ),
    Component(
        "2.15",
        "Internal audit and independent challenge",
        ("Assurance",),
        (
            Evidence(
                "internal_audit",
                "Internal audit",
                (
                    Confirmed("independent_of_builders", "the auditors also built the system"),
                    Count("overdue_findings", most=0),
                ),
            ),
        ),
    ),
    Component(
        "2.16",
        "Reporting and transparency",
        ("Oversight",),
        (
            Evidence(
                "management_report",
                "Management report",
                (
                    Text("reported_to"),
                    Confirmed("matches_inventory", "the report does not match the inventory"),
                ),
            ),
        ),
        expected_at_tier_4=True,
    ),
)

EVIDENCE: dict[str, Evidence] = {
    item.kind: item for component in COMPONENTS for item in component.evidence
}
