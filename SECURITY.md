# Security policy

## Reporting

Open a [security advisory](https://github.com/brianpelow/agent-exam-readiness/security/advisories/new) instead of a public issue.

## Scope

The tool reads local YAML files. It makes no network calls and runs no code from its inputs. It treats an inventory as untrusted: YAML aliases, merge keys, explicit tags, repeated keys, files over 2 MB and evidence paths outside the inventory folder are refused. Links are never opened. The HTML report escapes all input, holds no scripts and blocks network loading. A report never replaces the inventory, an evidence file or a source document named in one.

An inventory describes where a bank's AI controls are weak. Treat real inventories and reports as confidential, and do not commit them to a public repository.
