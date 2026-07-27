# Assumptions, Blockers, and Residual Risks

## Completed corrections

- Replaced the expired Apollo trigger dates with a rolling 30-day window.
- Added strict Apollo endpoint, pagination, result-key, dependency, date, and output-path validation.
- Added dependency-aware batch execution and failure blocking.
- Added provider retries and bounded cost controls.
- Added Apify run IDs, raw-data preservation, manifests, normalization, deduplication, and quality reports.
- Defined the previously missing AT-001–AT-014 acceptance contract.
- Added tests, CI, containerization, deployment, operations, and privacy documentation.

## External blockers

1. **Credentials:** no Apollo master API key or Apify token was supplied, so live paid/provider calls could not be executed.
2. **Community Actor mutability:** community Actor availability, pricing, and input schemas can change. Run `apify verify-actors` and confirm each current input schema immediately before collection.
3. **Platform and legal constraints:** public availability does not itself establish permitted collection or downstream use. Terms, robots directives, privacy obligations, and jurisdictional rules require operator review.
4. **No representative raw datasets:** source-specific normalization is implemented defensively, but each Actor's real output must be sampled and mapped before full-scale use.
5. **Separate product repository:** `reference/tracecrumb-first60.project.yaml` describes a React/Supabase application not included in this archive. Its deployment claims cannot be validated here.
6. **Licensing:** no license choice was supplied. The repository is publication-ready operationally, but reuse rights remain unspecified until the owner adds an intentional license.

## Safe production sequence

Static validation and tests → provider credentials → live Actor verification → 10-item pilots → output-schema review → quality report → privacy/terms review → full-scale authorization.
