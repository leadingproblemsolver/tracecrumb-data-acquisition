# Operations

## Apollo dependency graph

Searches 1–6 are independent. Search 7 consumes organization IDs from Search 6. The executable reads `00_run_manifest.csv`, computes dependency levels, blocks dependents after failure, and never guesses missing IDs.

## Apify execution

1. Verify all selected Actors.
2. Confirm the current Actor input schema in Apify.
3. Run exactly 10 pilot items with a cost cap.
4. Preserve the raw Actor dataset.
5. Normalize and apply AT-001–AT-014.
6. Inspect rejection reasons.
7. Proceed only at or above 70% acceptance.

## Exit codes

- `0`: command succeeded; processing gate passed where applicable.
- `1`: validation or batch run contains failures.
- `2`: configuration, credential, input, or provider error.
- `3`: processing completed, but the pilot failed the 70% scale gate.

## Failure recovery

- Apollo 429/5xx: requests retry with bounded exponential backoff.
- Apollo partial batch failure: successful outputs and manifests remain; failed dependents are blocked.
- Apify failed run: raw output is not fabricated; rerun under a new batch ID after diagnosis.
- Normalization failure: raw JSONL remains authoritative and can be reprocessed.
- Duplicate records: separated into `08_duplicates`, never silently discarded.

## Cost controls

- Apollo Organization Search is the only configured Apollo search that may consume search credits.
- Apify runs require `--max-cost-usd` and `--target-items`.
- The pipeline defaults to 10-item pilots and a $5 cap.
- Verify provider pricing immediately before execution; external pricing is not controlled by this repository.
