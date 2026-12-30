# Releasing

Only the owner publishes a release. An agent may prepare one and stops before step 4.

1. Set the version in `pyproject.toml` and `src/exam_readiness/__init__.py`. Date the changelog entry, and fill in "Results that change" when `rule_set` rose.
2. Rebuild the generated files (see [CONTRIBUTING.md](../CONTRIBUTING.md)) and merge once CI is green.
3. Run the Mutation workflow by hand and read the result.
4. Publish a GitHub release with a tag such as `v1.0.0`.

Publishing starts the Release workflow. It stops if the tag and the version differ. Then it runs the tests, builds the package, lists its dependencies in a CycloneDX file, signs a statement of where the build came from, and attaches the files to the release. Anyone can check a download:

```bash
gh attestation verify agent_exam_readiness-1.0.0-py3-none-any.whl --repo brianpelow/agent-exam-readiness
```

If publishing fails, run the failed job again. The first release is the first real test of that job, so publish it as a pre-release and check the files before announcing it.

To withdraw a bad release, mark it as a pre-release, say why at the top of its notes, and publish a fixed version. Do not move or reuse a tag.
