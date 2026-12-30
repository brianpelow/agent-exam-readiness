# Security policy

## Reporting

Open a [security advisory](https://github.com/brianpelow/agent-exam-readiness/security/advisories/new) instead of a public issue.

## Scope

The tool reads local YAML files. It makes no network calls and runs no code from its inputs. It treats an inventory as untrusted: YAML aliases, merge keys, explicit tags, repeated keys and files over 2 MB are refused.

An inventory describes where a bank's AI controls are weak. Treat real inventories and reports as confidential, and do not commit them to a public repository.
