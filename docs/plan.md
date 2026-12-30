# Plan for 1.0

Accepted by the owner on December 30, 2026, except the lines marked [A6] to [A8], which are proposals.

## Who it is for

The first user is the person who has to answer for one Tier 1 AI agent at a US national bank and cannot say today whether its tests describe the version now running. The reader is the executive that person reports to.

## What has to be true

| Assumption | How it will be tested |
|---|---|
| A bank can fill in one Tier 1 system from records it already has | Time three people outside this project doing it, with no help. [A6] It passes at one working day or less per system. Then time one renewal after a material change |
| The findings are news to them | Ask which gaps they already knew about |
| The rules read the OCC's tier profiles fairly | Ask a model risk or audit professional to challenge each rule |
| An executive can act on page one alone | Ask what they would do next after two minutes with it. [A6] It passes when two of three name the right next step unprompted |

## Success

- Three practitioners outside this project each run it on one system, real or disguised, by March 31, 2027. Today the number is zero.
- It counts as useful if each finds at least one gap they did not know about, and they reject no more than 20 percent of the findings.

## From release candidate to 1.0

1.0 means the input format, the JSON fields and the rule set are stable. It ships when the owner accepts it, and the two measures above are tested afterwards. The README keeps saying that no bank has used it until one has.

## When to stop

Archive the project if any of these happens:

- The OCC publishes its own assessment method or evidence list
- The rules fall more than 90 days behind a revision of the framework
- The three practitioners reject most of the findings

If fewer than three have run it by March 31, 2027, add nothing new and decide within 30 days whether to change the first user or archive it. If they reject more than 20 percent of the findings but not most, fix the rejected rules and test again first. [A7] If fewer than two of the three find a gap they did not know about, add nothing new and decide within 30 days whether to change the problem or archive it.

[A6] If either timed test misses its mark, simplify the records or page one and test again before adding anything new.

## How practitioners take part

[A8] Through the "Trial result" issue form, which asks for the time taken, the gaps that were new and the findings they reject. It warns against posting real system names or gaps. The owner invites the three people himself.

## Support

One maintainer, best effort, latest release only.
