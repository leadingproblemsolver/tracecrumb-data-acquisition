from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlencode

from .common import load_json, sha256_json, slugify, utc_now, write_json_atomic, write_jsonl_atomic
from .errors import ConfigurationError, ProviderError
from .http import HttpClient

TERMINAL = {"SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT"}


def actor_path(actor_id: str) -> str:
    return quote(actor_id.replace("/", "~"), safe="~")


def load_actor_map(path: Path) -> dict[str, Any]:
    value=load_json(path)
    if not isinstance(value,dict) or not isinstance(value.get("categories"),list):
        raise ConfigurationError(f"{path}: actor map must contain a categories array")
    names=[]
    for entry in value["categories"]:
        category=entry.get("category") if isinstance(entry,dict) else None
        if not category or category in names:
            raise ConfigurationError(f"{path}: missing or duplicate category {category!r}")
        names.append(category)
        if "primary_actor" not in entry and "discovery_actor" not in entry:
            raise ConfigurationError(f"{path}: {category} has no primary/discovery actor")
    return value


def category_entry(actor_map: dict[str,Any], category: str) -> dict[str,Any]:
    for entry in actor_map["categories"]:
        if entry["category"]==category:
            return entry
    raise ConfigurationError(f"Unknown Apify category: {category}")


def choose_actor(entry: dict[str,Any], role: str) -> str:
    key=f"{role}_actor"
    if key not in entry:
        aliases={"primary":"discovery_actor","backup":"backup_discovery_actor"}
        key=aliases.get(role,key)
    value=entry.get(key)
    if not value:
        raise ConfigurationError(f"Category {entry['category']} has no actor for role {role!r}")
    return str(value)


def verify_actor(actor_id: str, client: HttpClient | None=None) -> dict[str,Any]:
    client=client or HttpClient(retries=1)
    payload=client.request_json("GET",f"https://api.apify.com/v2/actors/{actor_path(actor_id)}",timeout=10)
    data=payload.get("data") if isinstance(payload,dict) else None
    if not isinstance(data,dict):
        raise ProviderError(f"Unexpected actor metadata response for {actor_id}")
    return {"actor_id":actor_id,"exists":True,"is_public":data.get("isPublic"),"modified_at":data.get("modifiedAt")}


def run_actor(
    *, actor_id: str, actor_input: dict[str,Any], category: str, batch_id: str,
    query: str, storage_root: Path, token: str, target_items: int=10,
    max_cost_usd: float=5.0, dry_run: bool=False, timeout_seconds: int=600,
    client: HttpClient | None=None,
) -> dict[str,Any]:
    client=client or HttpClient()
    started=utc_now()
    actor_slug=slugify(actor_id)
    base_manifest={
        "provider":"apify","category":category,"batch_id":batch_id,"actor_id":actor_id,
        "query":query,"input_sha256":sha256_json(actor_input),"target_items":target_items,
        "max_cost_usd":max_cost_usd,"started_at":started,"dry_run":dry_run,
    }
    if dry_run:
        manifest={**base_manifest,"status":"dry_run","finished_at":utc_now(),"input":actor_input}
        write_json_atomic(storage_root/"00_manifests"/category/f"{batch_id}.json",manifest)
        return manifest
    params=urlencode({"maxItems":target_items,"maxTotalChargeUsd":max_cost_usd})
    run_payload=client.request_json(
        "POST",f"https://api.apify.com/v2/actors/{actor_path(actor_id)}/runs?{params}",
        headers={"Authorization":f"Bearer {token}"},payload=actor_input,timeout=60,
    )
    run=(run_payload or {}).get("data") if isinstance(run_payload,dict) else None
    if not isinstance(run,dict) or not run.get("id"):
        raise ProviderError("Apify did not return a run ID")
    run_id=str(run["id"])
    deadline=time.monotonic()+timeout_seconds
    status=str(run.get("status",""))
    while status not in TERMINAL:
        if time.monotonic()>=deadline:
            raise ProviderError(f"Apify run {run_id} exceeded local wait timeout")
        wait=min(60,max(1,int(deadline-time.monotonic())))
        state=client.request_json(
            "GET",f"https://api.apify.com/v2/actor-runs/{quote(run_id)}?waitForFinish={wait}",
            headers={"Authorization":f"Bearer {token}"},timeout=wait+15,
        )
        run=(state or {}).get("data") if isinstance(state,dict) else None
        if not isinstance(run,dict):
            raise ProviderError(f"Invalid status response for Apify run {run_id}")
        status=str(run.get("status",""))
    if status!="SUCCEEDED":
        raise ProviderError(f"Apify run {run_id} ended with status {status}")
    items=client.request_json(
        "GET",f"https://api.apify.com/v2/actor-runs/{quote(run_id)}/dataset/items?format=json&clean=1",
        headers={"Authorization":f"Bearer {token}"},timeout=120,
    )
    if not isinstance(items,list) or not all(isinstance(item,dict) for item in items):
        raise ProviderError(f"Apify run {run_id} returned an invalid dataset")
    raw_path=storage_root/"02_raw"/category/actor_slug/run_id/"items.jsonl"
    write_jsonl_atomic(raw_path,items)
    manifest={
        **base_manifest,"run_id":run_id,"status":"succeeded","finished_at":utc_now(),
        "record_count":len(items),"raw_path":str(raw_path),
        "usage_usd":run.get("usageTotalUsd") or run.get("usageUsd"),
    }
    write_json_atomic(storage_root/"00_manifests"/category/f"{batch_id}.json",manifest)
    write_json_atomic(storage_root/"01_actor_inputs"/category/actor_slug/f"{batch_id}.json",actor_input)
    return manifest


def require_token() -> str:
    token=os.getenv("APIFY_TOKEN","").strip()
    if not token:
        raise ConfigurationError("APIFY_TOKEN is not set")
    return token
