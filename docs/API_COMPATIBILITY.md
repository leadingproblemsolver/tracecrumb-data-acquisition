# Provider API Compatibility

Verified on 2026-07-26 against current official provider documentation.

## Apollo

- People API Search: `POST https://api.apollo.io/api/v1/mixed_people/api_search`
- Organization Search: `POST https://api.apollo.io/api/v1/mixed_companies/search`
- Authentication: `x-api-key` header with a master API key.
- People search is configured as a no-search-credit endpoint and does not return email or phone data.
- Organization search may consume one credit per returned page.
- Search pagination is capped by the provider at 100 records per page.

Official references:

- https://docs.apollo.io/reference/people-api-search
- https://docs.apollo.io/reference/organization-search

## Apify

- Start Actor: `POST /v2/actors/{actorId}/runs`
- Poll run: `GET /v2/actor-runs/{runId}?waitForFinish=...`
- Retrieve default dataset: `GET /v2/actor-runs/{runId}/dataset/items`
- Public Actor metadata: `GET /v2/actors/{actorId}`
- Authentication is sent as `Authorization: Bearer ...`, not in query strings.
- `maxItems` and `maxTotalChargeUsd` are passed on Actor start for cost bounding.

Official references:

- https://docs.apify.com/api/v2/act-runs-post
- https://docs.apify.com/api/v2/actor-run-get
- https://docs.apify.com/api/v2/actor-run-dataset-items-get
- https://docs.apify.com/api/v2/act-get

Community Actor identifiers and their input schemas remain mutable external dependencies.
