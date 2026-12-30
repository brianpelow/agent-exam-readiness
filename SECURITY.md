# Security policy

## Reporting

Open a [security advisory](https://github.com/brianpelow/agent-exam-readiness/security/advisories/new) instead of a public issue.

## Scope

The tool reads local YAML files and writes local reports. It makes no network calls and runs no code from its inputs. It treats an inventory as untrusted: YAML aliases, duplicate keys, oversized files and evidence paths outside the inventory folder are refused, and report text is escaped.

An inventory describes where a bank's AI controls are weak. Treat real inventories and reports as confidential, and do not commit them to a public repository.
