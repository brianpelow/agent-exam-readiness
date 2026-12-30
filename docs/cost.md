# Cost and upkeep

The tool is free and runs on a laptop. The cost is the time to write the records and keep them current. Nobody has measured the hours yet. The [plan](plan.md) is to time three people outside this project. It times the first fill for each person, then one renewal after a material change.

| System | Records | Values to fill in |
|---|---|---|
| Vendor, Tiers 1 to 3 | 17 | 106 |
| Built in house, Tiers 1 to 3 | 16 | 98 |
| Vendor, Tier 4 | 8 | 50 |
| Built in house, Tier 4 | 7 | 42 |

Values include the record's kind, date, performer and source. A test keeps these counts true. An undecided system that could be Tier 1 is checked as Tier 1, so it costs the same as one.

## Renewals

Records last 6 months at Tier 1 and 12 months elsewhere. A Tier 1 vendor system therefore needs at least 34 records a year. A Tier 2 or 3 vendor system needs at least 17.

Each material change starts the count again, because earlier evidence describes the earlier system. Any vendor system at Tiers 1 to 3 that changes every quarter needs about 68 records a year. That is twice the base at Tier 1 and four times the base at Tiers 2 and 3. A Tier 4 system goes from 8 to 32. If that is more than the bank can sustain, group changes into fewer releases, without delaying a security or safety fix, or make the tests cheaper to repeat. Widening the window in the inventory hides the problem.

The first page lists what expires in the next 90 days. The JSON report gives an `expires_on` date for every record, so another tool can raise the work early.

## What it replaces

It replaces the search that starts when someone asks for evidence: which systems, which tier, which tests, how old, and whether the system has changed since. The tests, reviews and approvals still have to be done. Some may be work the bank already does. That has not been tested.

## Leaving

The inventory and evidence are plain text files in the bank's own repository. Stop running the tool and they still read as a register of systems and tests.
