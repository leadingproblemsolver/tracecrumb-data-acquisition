# Data Contract

## Authoritative stages

```text
00_manifests
01_actor_inputs
02_raw
03_discovered_urls
04_enriched
05_normalized
06_accepted
07_rejected
08_duplicates
09_reports
```

Raw provider output is immutable. Normalized records are derived and reproducible.

## Canonical normalized record

```json
{
  "record_id": "sha256",
  "source": {
    "category": "incident_report",
    "platform": "engineering.example.com",
    "query": "incident postmortem",
    "actor_id": "apify/website-content-crawler",
    "search_batch_id": "incident-20260726-pilot",
    "actor_run_id": "run-id",
    "canonical_url": "https://...",
    "collected_at": "ISO-8601",
    "published_at": "ISO-8601"
  },
  "document": {
    "title": "...",
    "author": "...",
    "body": "..."
  },
  "collection_quality": {
    "access_status": "accessible",
    "content_completeness": "full",
    "relevance_basis": "keyword_match"
  },
  "acceptance_tests": {
    "passed": true,
    "failed_test_ids": [],
    "warnings": []
  },
  "raw": {}
}
```

AT-001–AT-014 are defined in `configs/acceptance_tests.json` and implemented in `quality.py`. The supplied source pack referred to these IDs without defining them; this repository makes the contract explicit.
