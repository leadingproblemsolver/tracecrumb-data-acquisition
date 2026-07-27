# Release Validation Report

**Release:** `tracecrumb-data-acquisition` 1.0.0  
**Validated:** 2026-07-26  
**Disposition:** Repository-ready with explicitly credential-gated live verification remaining.

## Dependency order implemented

1. Static repository and configuration validation.
2. Provider configuration resolution.
3. Apollo dependency graph execution: Searches 1–6 first; Search 7 only after Search 6 output.
4. Apify Actor selection and bounded run creation.
5. Immutable raw dataset capture.
6. Normalization and provenance attachment.
7. AT-001–AT-014 evaluation.
8. Accepted, rejected, and duplicate partitioning.
9. Pilot report and 70% full-scale gate.

## Completed transformations

- Converted static CSV/JSON execution artifacts into an installable Python CLI.
- Replaced expired Apollo job-trigger dates with `{{today-30d}}` and `{{today}}` macros.
- Added endpoint, pagination, result-key, dependency, date, and path validation.
- Added independent-search parallelism with dependency blocking.
- Added bounded retries for transient provider failures.
- Added Apify asynchronous runs, status polling, cost caps, run IDs, and raw JSONL persistence.
- Separated Actor-role-specific discovery and extraction inputs.
- Added normalization for nine TraceCrumb source categories.
- Defined and implemented the previously unspecified AT-001–AT-014 contract.
- Added deterministic deduplication, pilot reports, and the 70% scale gate.
- Added zero-runtime-dependency packaging and a dependency-free PEP 517 build backend.
- Added Docker, Compose, GitHub Actions, operations, deployment, data, security, privacy, and API compatibility documentation.

## Executed validation

| Validation | Result |
|---|---|
| Python compile check | Pass |
| Offline unit/integration tests | **13/13 pass** |
| Static repository validation | Pass; 7 Apollo configs and 9 Apify categories |
| Full Apollo batch dry run | **7/7 dry-run manifests produced** |
| Quality pipeline smoke test | Pass; 1/1 accepted, 100% acceptance |
| Clean virtual-environment installation | Pass |
| Installed console command | Pass |
| Wheel creation | Pass |
| Reproducible wheel build | Pass; two builds byte-identical |
| JSON validation | Pass |
| YAML and GitHub workflow parsing | Pass |
| CSV parsing | Pass |
| Provider endpoint compatibility review | Pass against current official Apollo and Apify documentation |

## Credential-gated or environment-gated validation

- **Apollo live execution:** not run because no `APOLLO_API_KEY` was supplied.
- **Apify paid/live execution:** not run because no `APIFY_TOKEN` was supplied.
- **Community Actor verification:** implemented, but the Apify metadata service did not respond reliably from this execution environment. It must be rerun before a paid pilot.
- **Container runtime test:** Docker and Podman are not installed in this environment. Dockerfile and Compose configuration were statically reviewed but not executed here.

## External risks that remain

1. Community Apify Actors can be renamed, removed, repriced, or change input/output schemas.
2. Real Actor output samples may require source-specific field-map refinements.
3. Provider credentials, account entitlements, quotas, and pricing remain operator-controlled.
4. Collection must be approved against current platform terms, robots directives, privacy duties, and applicable law.
5. The supplied First-60 project YAML describes a separate React/Supabase repository that was not included and therefore was not deployed or validated.
6. No repository license was selected; publication is possible, but reuse rights remain unspecified.

## Immediate publication commands

```bash
python -m pip install .
tracecrumb-acquire --root . validate
python -m unittest discover -s tests -v
tracecrumb-acquire --root . apollo run --all --dry-run
```

## Live release gate

Before authorizing full-scale collection:

```text
credentials
→ live Actor verification
→ 10-item pilot
→ raw schema inspection
→ AT-001–AT-014 report
→ privacy/terms approval
→ acceptance rate >= 70%
→ full-scale run
```
