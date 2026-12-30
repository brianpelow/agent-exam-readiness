# Plan for 1.0

Draft. Items marked [A1] to [A5] are assumptions the owner has not confirmed.

## Who it is for

The first user is the person who has to answer for one Tier 1 AI agent at a US national bank and cannot say today whether its tests describe the version now running. The reader is the executive that person reports to.

## What has to be true

| Assumption | How it will be tested |
|---|---|
| A bank can fill in one Tier 1 system from records it already has | Time three people outside this project doing it, with no help |
| The findings are news to them | Ask which gaps they already knew about |
| The rules read the OCC's tier profiles fairly | Ask a model risk or audit professional to challenge each rule |
| An executive can act on page one alone | Ask what they would do next after two minutes with it |

## Success

- [A1] Three practitioners outside this project each run it on one system, real or disguised, by March 31, 2027. Today the number is zero.
- [A2] It counts as useful if each finds at least one gap they did not know about, and they reject no more than 20 percent of the findings.

## From release candidate to 1.0

1.0 means the input format, the JSON fields and the rule set are stable. [A3] It ships when the owner accepts it, and A1 and A2 are tested afterwards. The README keeps saying that no bank has used it until one has.

## When to stop

[A4] Archive the project if any of these happens:

- The OCC publishes its own assessment method or evidence list
- The rules fall more than 90 days behind a revision of the framework
- The three practitioners reject most of the findings

If fewer than three have run it by March 31, 2027, add nothing new and decide within 30 days whether to change the first user or archive it. If they reject more than 20 percent of the findings but not most, fix the rejected rules and test again first.

## Support

[A5] One maintainer, best effort, latest release only.
