# ADR 0003: Undecided systems get a range, not a guess

Status: accepted, 2026-12-30

## Context

Five factors move the tier, and their values make 720 combinations. The rules read from the OCC's four profiles decide 88 of them. The other 632 include real systems, such as an autonomous agent with moderate impact, and the framework does not say what to do with them. Reporting only "undecided" would tell a reader nothing about how serious the system is. Picking a tier would be a guess.

## Decision

An undecided system keeps no tier and gets a range. The main assumption is that more risk on a factor never makes a tier looser. It rests on two choices of ours: the order of each factor scale, and reading a factor that a profile does not mention as "any value". A system at least as risky as some Tier 2 system on every factor is therefore Tier 2 or stricter, and a system no riskier than some Tier 1 system can be as strict as Tier 1.

One more limit comes from the OCC's Tier 4 profile, which rules out direct action, customer or financial data, and any use a person does not fully control. An undecided system with one of these can be Tier 3 at the loosest.

Only the Tier 4 limits are applied this way. The Tier 3 profile describes typical traits, so a system that lacks one can still settle at Tier 3 when a person decides.

With the limit, every one of the 632 undecided combinations gets a range narrower than all four tiers.

A bank tier outside the range is flagged like any other conflict. A bank tier stricter than the range settles the question. A bank tier inside it stays open until a current risk assessment supports it (ADR 0004).

## Consequences

A person still decides. The range tells them which tiers are open and which factors kept each rule from firing. Tests confirm that the range is never empty, that adding risk never loosens it, and that the counts above are true.
