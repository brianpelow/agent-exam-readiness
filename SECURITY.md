# Security policy

## Reporting

Open a [security advisory](https://github.com/brianpelow/agent-exam-readiness/security/advisories/new) instead of a public issue. One person maintains this project, so there is no guaranteed response time. If a report has had no answer after 90 days, publish it.

Fixes go into the latest release only.

## Threat model

The tool runs locally or in CI. It reads YAML files that several teams may edit and writes two report files. It has no server, no credentials and no network access.

| Threat | Protection | What remains |
|---|---|---|
| An inventory tries to run code or exhaust memory | Strict YAML with no tags, aliases or merge keys. Limits of 2 MB a file, 20 MB of evidence and 1,000 systems | Hostile files inside those limits can still take ten minutes or more. Set a time limit on the CI job |
| An input hides a value behind another | Repeated keys, unknown fields and unknown values are refused | None known |
| A path reaches outside the inventory folder | Evidence and source paths that leave the folder are refused, including through links | None known |
| A report overwrites something it should not | Inputs and source documents are never replaced. Drafts use a random name and will not follow a planted link | A report path given on the command line is replaced, as asked |
| Text in an inventory attacks the reader | HTML is escaped, holds no scripts and blocks network loading. Text cannot start a line of output, and `##` is broken up, so GitHub and Azure do not read it as a command | Links to `https` sources are clickable. The tool never opens them |
| Another user on the machine reads a report | A new report is readable only by the person who ran the tool. One that is replaced keeps its mode and group. When the group cannot be kept, group access is removed | Copies are not controlled. Windows uses the folder's own rules |
| Someone edits a report afterwards | The JSON lists the SHA-256 of the inventory and each evidence file, and the page prints a short combined value. Run the tool again on the same inputs to compare | The report is not signed, and source documents are not hashed |
| A person records something false | An owner cannot approve the system or perform its independent tests. Notes point out a source shared by several records | Everything else in a record is taken as stated. Role names are compared as text, so a disguised name passes |
| A dependency or build is tampered with | One runtime dependency, a locked environment, a pinned build tool, and actions pinned by commit. Releases carry a signed statement of origin | PyYAML itself is trusted |

## Confidentiality

A real inventory or report shows where a bank's AI controls are weak. Reports that are not synthetic are marked confidential, on the page and in the JSON. Do not commit them to a public repository, and limit who can read CI logs, because the summary names systems and gaps.
