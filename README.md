# TraceCrumb Data Acquisition

Production-oriented acquisition pipeline for TraceCrumb First-60. It turns Apollo search definitions and Apify Actor runs into reproducible, provenance-bearing datasets with normalization, deduplication, fourteen explicit acceptance tests, pilot reports, and a hard 70% full-scale gate.

## What is executable

- Apollo People and Organization searches with dependency-aware ordering.
- Dynamic rolling job-trigger dates; no stale hard-coded collection window.
- Optional parallel execution for independent Apollo searches.
- Apify Actor metadata verification and cost-capped asynchronous runs.
- Immutable raw JSONL capture keyed by category, Actor, and run ID.
- Generic normalization across nine evidence categories.
- AT-001–AT-014 quality evaluation, duplicate separation, and pilot reporting.
- Static repository validation, credential diagnostics, tests, container image, and CI.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install .
tracecrumb-acquire --root . validate
python -m unittest discover -s tests -v
```

## Dry-run every Apollo search

```bash
tracecrumb-acquire --root . apollo run --all --dry-run
```

No credential is required for a dry run. The command validates configuration, resolves the rolling 30-day date window, respects Search 7's dependency on Search 6, and writes request manifests under `var/apollo/manifests/`.

## Live Apollo run

```bash
export APOLLO_API_KEY="..."
tracecrumb-acquire --root . apollo run --all --output-root var/apollo --workers 1
```

`--workers` may be raised to execute independent searches concurrently, but `1` is the safe default because account-specific rate limits vary. Search 7 cannot run until Search 6 has produced organization IDs.

## Verify Apify Actors

```bash
tracecrumb-acquire --root . apify verify-actors
```

Run this immediately before any paid pilot. Community Actor availability and schemas are external mutable dependencies.

## Dry-run an Apify pilot

```bash
tracecrumb-acquire --root . apify run   --category reddit_thread   --batch-id reddit-20260726-pilot   --query '"same incident again"'   --dry-run
```

## Live Apify pilot

```bash
export APIFY_TOKEN="..."
tracecrumb-acquire --root . apify run   --category reddit_thread   --batch-id reddit-20260726-pilot   --query '"same incident again"'   --target-items 10   --max-cost-usd 5
```

The runner starts the Actor asynchronously, polls to a terminal status, captures the run ID, downloads its default dataset, and preserves raw records without mutation.

## Normalize and quality-gate raw results

```bash
tracecrumb-acquire --root . process   --category incident_report   --input var/acquisition/02_raw/incident_report/ACTOR/RUN/items.jsonl   --actor-id apify/website-content-crawler   --batch-id incident-20260726-pilot   --run-id RUN   --query '"incident postmortem" "initial hypothesis"'
```

Exit code `0` means the pilot passed the 70% full-scale gate. Exit code `3` means processing succeeded but the gate failed.

## Data flow

```text
Provider configuration
→ validated request
→ immutable raw capture
→ normalized record
→ AT-001–AT-014
→ accepted / rejected / duplicate
→ pilot report
→ full-scale decision
```

## Repository map

```text
configs/apollo/              Apollo search contracts and dependency manifest
configs/apify/               Actor map, pilot inputs, templates, storage contract
configs/acceptance_tests.json Quality-gate specification
src/tracecrumb_acquisition/  Executable package
tests/                       Offline unit and repository validation tests
docs/                        Deployment, operations, data, privacy, and risk guides
reference/                    Product specification supplied with the source bundle
var/                          Runtime output; ignored except for .gitkeep
```

## Hard operational boundaries

- This repository does not send outreach or reveal contact details.
- Apollo search results are sourcing candidates, not validated people or accounts.
- Discovery snippets do not count as source documents.
- Public collection must respect applicable law, platform terms, robots directives, and data-minimization requirements.
- The included First-60 project YAML describes a separate product repository and is preserved only as reference truth.

See [Deployment](docs/DEPLOYMENT.md), [Operations](docs/OPERATIONS.md), [Data Contract](docs/DATA_CONTRACT.md), and [Assumptions and Risks](docs/ASSUMPTIONS_AND_RISKS.md).
