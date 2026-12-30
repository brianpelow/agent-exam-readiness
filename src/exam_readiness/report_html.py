"""The executive report: one printable page with no scripts and nothing to fetch."""

from __future__ import annotations

import hashlib
from html import escape

from . import __version__
from .assess import Assessment, ComponentResult, Item, SystemResult
from .tiers import RULE_SET, RULES
from .wording import (
    DUE_SOON_DAYS,
    FRAMEWORK,
    FRAMEWORK_LINK,
    LIMITS,
    STATUS_MEANINGS,
    decisions,
    due_soon,
    freshness_sentence,
    gap_titles,
    headline,
    joined,
    rules_tier,
    tier_question,
    tier_sentence,
)

STATUS_WORDS = {
    "failed": "Failed",
    "missing": "Missing",
    "stale": "Stale",
    "thin": "Thin",
    "ready": "Ready",
    "not_expected": "Not asked for at Tier 4 (this project's choice)",
    "not_applicable": "Not applicable",
}

SOURCE_WORDS = {
    "file_present": " (file present)",
    "file_missing_or_empty": " (file missing or empty)",
}

KIND_WORDS = {"agent": "AI agent", "generative": "Generative AI"}

STYLE = """
:root { --ink: #1b2430; --soft: #5a6675; --line: #d5dbe2; --page: #ffffff; --band: #f3f5f8;
  --failed: #a3161f; --missing: #a3161f; --stale: #8a5200; --thin: #8a5200; --ready: #1d6b3f; }
* { box-sizing: border-box; }
body { margin: 0; background: var(--page); color: var(--ink);
  font: 16px/1.5 "Segoe UI", system-ui, -apple-system, "Helvetica Neue", Arial, sans-serif; }
main { max-width: 1040px; margin: 0 auto; padding: 40px 28px 72px; }
h1, h2, h3 { font-family: Georgia, "Times New Roman", serif; font-weight: 600; line-height: 1.2; }
h1 { font-size: 38px; margin: 6px 0 10px; }
h2 { font-size: 25px; margin: 52px 0 12px; }
h3 { font-size: 21px; margin: 0 0 4px; }
p { margin: 0 0 12px; max-width: 72ch; }
.meta, .quiet { color: var(--soft); }
.synthetic { border: 1px solid var(--stale); color: var(--stale); padding: 8px 12px;
  display: inline-block; margin: 0 0 18px; font-weight: 600; }
.lead { font-size: 18px; } .codes { font-size: 13px; }
.scroll { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; font-size: 15px; }
th { text-align: left; font-weight: 600; color: var(--soft); border-bottom: 2px solid var(--ink); }
th, td { padding: 10px 14px 10px 0; vertical-align: top; }
td { border-bottom: 1px solid var(--line); }
td, h3, p, li, dd { overflow-wrap: anywhere; }
.tier { white-space: nowrap; }
.s { font-weight: 600; }
.failed { color: var(--failed); } .missing { color: var(--missing); }
.stale { color: var(--stale); } .thin { color: var(--thin); } .ready { color: var(--ready); }
.not_expected, .not_applicable { color: var(--soft); font-weight: 400; }
.evidence th:nth-child(1) { width: 22%; } .evidence th:nth-child(2) { width: 15%; }
.evidence th:nth-child(3) { width: 11%; } .evidence th:nth-child(4) { width: 20%; }
.first th:nth-child(1) { width: 36%; } .first th:nth-child(2) { width: 7%; }
.first th:nth-child(3) { width: 14%; }
section.system { border-top: 2px solid var(--ink); padding-top: 18px; margin-top: 44px; }
dl { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 10px 18px;
  margin: 14px 0 18px; }
dt { color: var(--soft); font-size: 14px; } dd { margin: 0; }
a { color: #1f4e8c; } li { margin-bottom: 8px; max-width: 72ch; }
.gaps { margin: 0; } .gaps div { margin-bottom: 4px; }
@media (max-width: 640px) { main { padding: 24px 16px 48px; } h1 { font-size: 30px; } }
@media print {
  @page { margin: 9mm 11mm; }
  body { font-size: 10pt; line-height: 1.35; } main { max-width: none; padding: 0; }
  h1 { font-size: 19pt; margin: 0 0 5pt; }
  .synthetic { padding: 2pt 6pt; margin: 0 0 6pt; }
  h2 { font-size: 13pt; margin: 10pt 0 4pt; } h3 { font-size: 14pt; }
  p, li { max-width: none; margin-bottom: 2pt; } ul { margin: 0; }
  table { font-size: 8.5pt; } th, td { padding: 2.5pt 7pt 2.5pt 0; }
  dl { grid-template-columns: repeat(4, 1fr); gap: 5pt 10pt; margin: 6pt 0; }
  dt { font-size: 8.5pt; } .lead { font-size: 10.5pt; }
  .foot { font-size: 8pt; } .codes { font-size: 7.5pt; }
  .screen { display: none; }
  section.system { break-before: page; margin-top: 0; } tr, dl, li { break-inside: avoid; }
  thead { display: table-header-group; } .scroll { overflow: visible; }
}
"""


def _words(value: str) -> str:
    return escape(value.replace("_", " "))


def _gaps(result: SystemResult) -> str:
    parts = []
    question = tier_question(result)
    if question:
        label, sentence = question
        parts.append(f'<div><span class="s failed">{label}:</span> {escape(sentence)}</div>')
    for status, titles in gap_titles(result).items():
        label = f"{STATUS_WORDS[status]}:"
        parts.append(f'<div><span class="s {status}">{label}</span> {escape(joined(titles))}</div>')
    return f'<div class="gaps">{"".join(parts)}</div>'


def _attention(assessment: Assessment) -> str:
    rows = "".join(
        f'<tr data-system="{escape(r.system.id)}">'
        f'<td><a href="#{escape(r.system.id)}">{escape(r.system.name)}</a>'
        f"<div>{escape(r.system.purpose)}</div>"
        f'<div class="quiet">{escape(r.system.owner)}</div></td>'
        f'<td class="tier">{r.system.declared_tier or "Not set"}</td>'
        f'<td class="tier">{escape(rules_tier(r))}</td>'
        f"<td>{_gaps(r)}</td></tr>"
        for r in assessment.systems
        if r.needs_attention
    )
    if not rows:
        return "<p>No systems need attention under these rules.</p>"
    return (
        '<div class="scroll"><table class="first"><thead><tr><th>System and owner</th>'
        "<th>Bank's tier</th><th>Tier under these rules</th><th>What needs attention</th>"
        f"</tr></thead><tbody>{rows}</tbody></table></div>"
        '<p class="quiet">Failed controls and tier conflicts come first, then the strictest tier. '
        "Tier 1 is the strictest.</p>"
    )


def _clear(assessment: Assessment) -> str:
    clear = [r for r in assessment.systems if not r.needs_attention]
    if not clear:
        return ""
    items = "".join(
        f'<li><a href="#{escape(r.system.id)}">{escape(r.system.name)}</a>, '
        f"{escape(r.system.owner)}. {escape(tier_sentence(r))}{_caution(r)}</li>"
        for r in clear
    )
    count = "1 system has" if len(clear) == 1 else f"{len(clear)} systems have"
    return f"<h2>{count} no gaps in the records supplied</h2><ul>{items}</ul>"


def _due(assessment: Assessment) -> str:
    lines = [(r, due_soon(r, assessment)) for r in assessment.systems]
    items = "; ".join(f"{escape(r.system.name)}, {escape(line)}" for r, line in lines if line)
    if not items:
        return ""
    return f"<p><strong>Expiring within {DUE_SOON_DAYS} days:</strong> {items}.</p>"


def _source(item: Item) -> str:
    if item.record is None:
        return ""
    source = item.record.source
    date = item.record.date.isoformat() if item.record.date else "Undated"
    who = escape(item.record.performed_by or "Performer not stated")
    if source.startswith("https://"):
        shown = source.removeprefix("https://")
        source = f'<a href="{escape(source)}">{escape(shown)}</a>'
    else:
        source = escape(source or "No source")
    note = SOURCE_WORDS.get(item.record.source_check, "")
    return f'{date}, {who}. <span class="quiet">{source}{note}</span>'


def _status(component: ComponentResult, item: Item) -> str:
    word = STATUS_WORDS[item.status]
    partly = component.not_assessed and item.status == "ready"
    return f"{word} (partly assessed)" if partly else word


def _rows(component: ComponentResult, owner: str) -> str:
    rows = []
    for index, item in enumerate(component.items):
        name = f"{component.id} {escape(component.name)}" if index == 0 else ""
        detail = ". ".join(escape(reason[:1].upper() + reason[1:]) for reason in item.reasons)
        detail += "".join(
            f'<div class="quiet">{escape(note[:1].upper() + note[1:])}</div>' for note in item.notes
        )
        if component.not_assessed:
            skipped = f"Not assessed: {joined(component.not_assessed)}"
            detail += f'<div class="quiet">{escape(skipped)}</div>'
        rows.append(
            f'<tr data-component="{component.id}" data-owner="{escape(owner)}"><td>{name}</td>'
            f"<td>{escape(item.title)}</td>"
            f'<td><span class="s {item.status}">{_status(component, item)}</span></td>'
            f"<td>{detail}</td><td>{_source(item)}</td></tr>"
        )
    return "".join(rows)


def _caution(result: SystemResult) -> str:
    """Names a high-risk factor the OCC's tier profile is silent on."""
    names = result.tier.not_weighed
    if not names:
        return ""
    values = joined([f"{_words(n)} ({_words(result.system.factors[n])})" for n in names])
    return f" Not weighed, because the OCC profile for this tier does not mention it: {values}."


def _why(result: SystemResult) -> str:
    tier = result.tier
    if tier.tier:
        factors = joined([_words(name) for name in tier.decided_by])
        return (
            f"Rule {tier.rule_id}: {escape(tier.summary)}. Decided by {factors}.{_caution(result)}"
        )
    decide = ""
    if result.needs_tier_decision:
        decide = (
            " A person must decide. To settle it, set the bank's tier to one these rules allow and "
            "record a current risk assessment that gives the same tier."
        )
    return f"{escape(tier.summary)}.{decide} {_nearest(result)}"


def _nearest(result: SystemResult) -> str:
    """The closest rules in words, then every rule by its ID."""
    blocked = result.tier.blocked_by
    fewest = min(len(names) for names in blocked.values())
    close = []
    for rule in RULES:
        names = blocked[rule.id]
        if len(names) == fewest:
            found = joined([f"{_words(n)} is {_words(result.system.factors[n])}" for n in names])
            wanted = joined(
                [f"{_words(n)} {joined([_words(v) for v in rule.needs[n]], 'or')}" for n in names]
            )
            close.append(f"Closest to Tier {rule.tier}, which needs {wanted}. Here {found}.")
    every = "; ".join(
        f"{rule} did not fit on {joined([_words(name) for name in names])}"
        for rule, names in blocked.items()
    )
    return f'{" ".join(close)} <span class="codes">All rules: {every}.</span>'


def _system(result: SystemResult) -> str:
    system = result.system
    factors = "".join(
        f"<div><dt>{_words(name).capitalize()}</dt><dd>{_words(value).capitalize()}</dd></div>"
        for name, value in system.factors.items()
    )
    rows = "".join(_rows(component, system.id) for component in result.components)
    return (
        f'<section class="system" id="{escape(system.id)}"><h3>{escape(system.name)}</h3>'
        f'<p class="meta">{KIND_WORDS[system.kind]}. {escape(system.owner)}. '
        f"Last material change {system.last_material_change.isoformat()}.</p>"
        f"<p>{escape(system.purpose)}</p>"
        f"<p><strong>{escape(tier_sentence(result))}</strong> "
        f"Evidence is checked as Tier {result.checked_as}.</p>"
        f"{_gaps(result) if result.needs_attention else ''}"
        f'<p class="quiet">{_why(result)}</p><dl>{factors}</dl>'
        '<div class="scroll"><table class="evidence"><thead><tr><th>Component</th><th>Evidence</th>'
        "<th>Status</th><th>Why</th><th>Record (links not opened)</th></tr></thead>"
        f"<tbody>{rows}</tbody></table></div></section>"
    )


def _fingerprint(assessment: Assessment) -> str:
    """One short value that changes when any input file changes."""
    digests = [assessment.inventory.digest, *assessment.evidence.digests.values()]
    return hashlib.sha256("".join(digests).encode()).hexdigest()[:16]


def render_html(assessment: Assessment) -> str:
    inventory = assessment.inventory
    title = f"AI exam readiness: {inventory.institution}"
    label = (
        "Synthetic data. No real institution."
        if inventory.synthetic
        else "Confidential. Describes where controls are weak."
    )
    banner = f'<p class="synthetic">{label}</p>'
    meanings = "".join(
        f'<span class="s {status}">{STATUS_WORDS[status]}:</span> {escape(meaning)}. '
        for status, meaning in STATUS_MEANINGS
    )
    systems = "".join(_system(result) for result in assessment.systems)
    limits = "".join(f"<li>{escape(limit)}</li>" for limit in LIMITS)
    page = (
        '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
        "style-src 'unsafe-inline'\">"
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{escape(title)}</title><style>{STYLE}</style></head><body><main>"
        f'<p class="meta">{escape(inventory.institution)}. AI exam readiness as of '
        f"{assessment.as_of.isoformat()}</p>"
        f"<h1>{escape(headline(assessment))}</h1>"
        f"{banner}"
        f'<p class="lead">{escape(decisions(assessment))}</p>'
        f"{_attention(assessment)}"
        f"<p>{meanings}This report sets no due dates. Agree one with each owner.</p>"
        f"{_due(assessment)}{_clear(assessment)}"
        f"<h2>This report checks records, not whether a system is safe</h2><ul>{limits}</ul>"
        f'<p class="quiet foot">{escape(freshness_sentence(inventory.freshness))} '
        f'Based on <a href="{FRAMEWORK_LINK}">{escape(FRAMEWORK)}</a>. '
        f"agent-exam-readiness {__version__}, rule set {RULE_SET}. "
        f"Inputs {_fingerprint(assessment)}.</p>"
        f'<h2 class="screen">Evidence for each system</h2>{systems}'
        "</main></body></html>\n"
    )
    return page.encode("ascii", "xmlcharrefreplace").decode("ascii")
