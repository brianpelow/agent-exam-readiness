"""What each evidence field means, for the docs and the blank template."""

from __future__ import annotations

MEANINGS = {
    "permitted_uses": "what the system may do",
    "prohibited_actions": "what it must never do",
    "escalation_trigger": "when it must hand over to a person",
    "assessed_tier": "the tier the assessment reached",
    "rationale": "why",
    "reviewer_role": "who reviews the system's work",
    "can_stop_system": "that person can halt it",
    "overrides_logged": "decisions to overrule it are recorded",
    "approved_by": "who approved it to operate",
    "approved": "approval was given",
    "result": "how the test ended",
    "repeated_runs": (
        "times the same test was run, since one run of a generative system proves little"
    ),
    "data_sources": "data the system reads",
    "access_reviewed": "who and what can reach that data was reviewed",
    "retention_days": "how long inputs and outputs are kept",
    "vendor_training_blocked": (
        "the vendor cannot train models on the bank's data. Not checked for systems built in house"
    ),
    "obligations": "laws and rules that apply",
    "outputs_tested": "outputs were tested against them",
    "provider": "the vendor",
    "incident_notice_hours": "hours the vendor has to report an incident",
    "change_notice_days": "days of notice before the vendor changes the service",
    "seconds_to_stop": "time from the stop order to the last action",
    "fallback": "how the work continues without the system",
    "threats_tested": "attacks that were tried",
    "measures": "what is monitored",
    "alert_threshold": "the level that raises an alert",
    "breaches_escalated": "every breach was escalated. Also `true` when there were none",
    "cases_run": "hostile or unusual cases tried",
    "decisions_sampled": "past decisions picked for the test",
    "decisions_rebuilt": "how many could be fully reconstructed from records alone",
    "independent_of_builders": "the auditors did not build or validate the system",
    "overdue_findings": "audit findings past their due date",
    "reported_to": "the committee or executive",
    "matches_inventory": "the report lists the same systems as the inventory",
}
