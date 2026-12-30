"""The machine-readable report. Key order is fixed, so output is stable."""

from __future__ import annotations

import json

from . import __version__
from .assess import GAPS, Assessment, ComponentResult, Item, SystemResult
from .wording import FRAMEWORK, FRAMEWORK_LINK, LIMITS

REPORT_FORMAT = 1


def summary(assessment: Assessment) -> dict[str, int]:
    systems = assessment.systems
    return {
        "systems": len(systems),
        "needing_attention": sum(s.needs_attention for s in systems),
        "tier_conflicts": sum(s.comparison == "bank_less_strict" for s in systems),
        "undecided": sum(s.needs_tier_decision for s in systems),
        "not_declared": sum(s.system.declared_tier is None for s in systems),
        **{status: sum(s.count(status) for s in systems) for status in GAPS},
    }


def _item(item: Item) -> dict:
    record = item.record
    return {
        "kind": item.kind,
        "status": item.status,
        "reasons": list(item.reasons),
        "notes": list(item.notes),
        "date": record.date.isoformat() if record and record.date else None,
        "performed_by": record.performed_by if record else None,
        "source": record.source if record else None,
    }


def _component(component: ComponentResult) -> dict:
    return {
        "id": component.id,
        "name": component.name,
        "pillars": list(component.pillars),
        "status": component.status,
        "evidence": [_item(item) for item in component.items],
        "not_assessed": list(component.not_assessed),
    }


def _system(result: SystemResult) -> dict:
    system, tier = result.system, result.tier
    return {
        "id": system.id,
        "name": system.name,
        "kind": system.kind,
        "owner": system.owner,
        "purpose": system.purpose,
        "last_material_change": system.last_material_change.isoformat(),
        "needs_attention": result.needs_attention,
        "bank_tier": system.declared_tier,
        "rules_tier": tier.tier,
        "rules_range": [tier.strictest, tier.loosest],
        "rule": tier.rule_id,
        "decided_by": list(tier.decided_by),
        "not_weighed": list(tier.not_weighed),
        "blocked_by": {rule: list(factors) for rule, factors in tier.blocked_by.items()},
        "comparison": result.comparison,
        "needs_tier_decision": result.needs_tier_decision,
        "checked_as_tier": result.checked_as,
        "factors": dict(system.factors),
        "components": [_component(component) for component in result.components],
    }


def render_json(assessment: Assessment) -> str:
    inventory = assessment.inventory
    report = {
        "report_format": REPORT_FORMAT,
        "tool": {"name": "agent-exam-readiness", "version": __version__},
        "framework": {"name": FRAMEWORK, "link": FRAMEWORK_LINK},
        "limits": list(LIMITS),
        "institution": inventory.institution,
        "synthetic": inventory.synthetic,
        "as_of": assessment.as_of.isoformat(),
        "freshness_months": {
            "tier_1": inventory.freshness.tier_1_months,
            "other": inventory.freshness.other_months,
        },
        "summary": summary(assessment),
        "systems": [_system(result) for result in assessment.systems],
    }
    return json.dumps(report, indent=2, ensure_ascii=True) + "\n"
