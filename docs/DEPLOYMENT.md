# Deployment

## Dependency order

1. Install Python 3.11+ or build the container.
2. Validate repository configuration.
3. Run offline tests.
4. Supply provider credentials through environment variables.
5. Live-verify Apify Actors before paid runs.
6. Execute 10-record pilots.
7. Process and quality-gate the raw datasets.
8. Scale only when the report's `full_scale_gate_passed` is `true`.

## Local installation

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install .
tracecrumb-acquire --root . validate
python -m unittest discover -s tests -v
```

## Container

```bash
cp .env.example .env
# Populate only the credentials needed for the intended command.
docker compose build
docker compose run --rm acquisition --root /app validate
```

Apollo example:

```bash
docker compose run --rm acquisition --root /app apollo run --all --output-root var/apollo
```

## Release verification

```bash
make check
docker build -t tracecrumb-data-acquisition:1.0.0 .
docker run --rm tracecrumb-data-acquisition:1.0.0 --root /app validate
```

## Secrets

- `APOLLO_API_KEY`: required for live Apollo calls.
- `APIFY_TOKEN`: required for live Apify runs.

Never place credentials in CSV, JSON, manifests, command history, images, or committed `.env` files.

## Rollback

The pipeline is append-oriented. Roll back code by deploying the previous immutable image tag. Do not delete raw run data during rollback. Reprocess preserved raw JSONL with the previous package version if normalized outputs must be reproduced.
