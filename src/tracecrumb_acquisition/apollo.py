from __future__ import annotations

import csv
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from .common import sha256_json, utc_now, write_json_atomic
from .errors import ConfigurationError, ProviderError
from .http import HttpClient

PEOPLE_ENDPOINT = "https://api.apollo.io/api/v1/mixed_people/api_search"
ORGANIZATION_ENDPOINT = "https://api.apollo.io/api/v1/mixed_companies/search"
ALLOWED_ENDPOINTS = {PEOPLE_ENDPOINT: "people", ORGANIZATION_ENDPOINT: "organizations"}
CONTROL_FIELDS = {
    "search_name", "endpoint", "result_key", "per_page", "max_pages",
    "dependency_result_file", "dependency_source_column", "output_file",
}
META_PREFIX = "meta_"
ARRAY_FIELDS = {
    "person_titles[]", "person_seniorities[]", "person_locations[]",
    "organization_locations[]", "organization_num_employees_ranges[]",
    "q_organization_keyword_tags[]", "q_organization_job_titles[]",
    "contact_email_status[]", "organization_ids[]",
}
DATE_FIELDS = {
    "organization_job_posted_at_range[min]",
    "organization_job_posted_at_range[max]",
}


@dataclass(frozen=True)
class ApolloConfig:
    path: Path
    values: dict[str, str]

    @property
    def name(self) -> str:
        return self.values["search_name"]

    @property
    def output_file(self) -> str:
        return self.values["output_file"]

    @property
    def dependency_file(self) -> str:
        return self.values.get("dependency_result_file", "")


def split_multi(value: str) -> list[str]:
    return [part.strip() for part in value.split(";") if part.strip()]


def resolve_macro(value: str, today: date | None = None) -> str:
    current = today or date.today()
    if value == "{{today}}":
        return current.isoformat()
    if value.startswith("{{today-") and value.endswith("d}}"):
        raw = value[len("{{today-"):-len("d}}")]
        try:
            days = int(raw)
        except ValueError as exc:
            raise ConfigurationError(f"Invalid date macro: {value}") from exc
        return (current - timedelta(days=days)).isoformat()
    return value


def read_config(path: Path) -> ApolloConfig:
    try:
        with path.open("r", newline="", encoding="utf-8-sig") as handle:
            rows = list(csv.DictReader(handle))
    except OSError as exc:
        raise ConfigurationError(f"Cannot read Apollo config {path}: {exc}") from exc
    if len(rows) != 1:
        raise ConfigurationError(f"{path.name}: expected exactly one configuration row")
    values = {key: (value or "").strip() for key, value in rows[0].items() if key}
    config = ApolloConfig(path=path, values=values)
    validate_config(config)
    return config


def validate_config(config: ApolloConfig) -> None:
    required = ["search_name", "endpoint", "result_key", "per_page", "max_pages", "output_file"]
    missing = [field for field in required if not config.values.get(field)]
    if missing:
        raise ConfigurationError(f"{config.path.name}: missing required fields: {', '.join(missing)}")
    endpoint = config.values["endpoint"]
    if endpoint not in ALLOWED_ENDPOINTS:
        raise ConfigurationError(f"{config.path.name}: unsupported Apollo endpoint {endpoint}")
    expected = ALLOWED_ENDPOINTS[endpoint]
    if config.values["result_key"] != expected:
        raise ConfigurationError(f"{config.path.name}: result_key must be {expected!r}")
    try:
        per_page = int(config.values["per_page"])
        max_pages = int(config.values["max_pages"])
    except ValueError as exc:
        raise ConfigurationError(f"{config.path.name}: per_page and max_pages must be integers") from exc
    if not 1 <= per_page <= 100:
        raise ConfigurationError(f"{config.path.name}: per_page must be 1..100")
    if not 1 <= max_pages <= 500:
        raise ConfigurationError(f"{config.path.name}: max_pages must be 1..500")
    output = Path(config.output_file)
    if output.name != config.output_file or output.suffix.lower() != ".csv":
        raise ConfigurationError(f"{config.path.name}: output_file must be a plain CSV filename")
    dep_file = config.values.get("dependency_result_file", "")
    dep_col = config.values.get("dependency_source_column", "")
    if bool(dep_file) != bool(dep_col):
        raise ConfigurationError(f"{config.path.name}: dependency file and column must be supplied together")
    if dep_file and Path(dep_file).name != dep_file:
        raise ConfigurationError(f"{config.path.name}: dependency_result_file must be a plain filename")
    resolved = {key: resolve_macro(config.values.get(key, "")) for key in DATE_FIELDS}
    if all(resolved.values()):
        try:
            start = date.fromisoformat(resolved["organization_job_posted_at_range[min]"])
            end = date.fromisoformat(resolved["organization_job_posted_at_range[max]"])
        except ValueError as exc:
            raise ConfigurationError(f"{config.path.name}: invalid job date range") from exc
        if start > end:
            raise ConfigurationError(f"{config.path.name}: job date minimum exceeds maximum")


def flatten(value: Any, prefix: str = "") -> dict[str, Any]:
    out: dict[str, Any] = {}
    if isinstance(value, dict):
        for key, child in value.items():
            child_prefix = f"{prefix}.{key}" if prefix else str(key)
            out.update(flatten(child, child_prefix))
    elif isinstance(value, list):
        if all(not isinstance(item, (dict, list)) for item in value):
            out[prefix] = ";".join("" if item is None else str(item) for item in value)
        else:
            out[prefix] = json.dumps(value, ensure_ascii=False, sort_keys=True)
    else:
        out[prefix] = value
    return out


def _dependency_values(output_root: Path, filename: str, column: str) -> list[str]:
    path = output_root / filename
    if not path.exists():
        raise ConfigurationError(f"Dependency output missing: {path}")
    values=[]
    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            aliases = [column]
            if column == "id":
                aliases.extend(["organization_id", "organization.id"])
            value = next(((row.get(name) or "").strip() for name in aliases if (row.get(name) or "").strip()), "")
            if value:
                values.append(value)
    values=list(dict.fromkeys(values))
    if not values:
        raise ConfigurationError(f"{filename}: no dependency values found in column {column!r}")
    return values


def build_params(
    config: ApolloConfig, page: int, output_root: Path, today: date | None = None,
    *, allow_dependency_placeholder: bool = False,
) -> list[tuple[str, str]]:
    params=[]
    for key,value in config.values.items():
        if not value or key in CONTROL_FIELDS or key.startswith(META_PREFIX):
            continue
        value=resolve_macro(value,today=today)
        if key in ARRAY_FIELDS:
            params.extend((key,item) for item in split_multi(value))
        else:
            params.append((key,value))
    if config.dependency_file:
        column=config.values["dependency_source_column"]
        if allow_dependency_placeholder:
            params.append(("organization_ids[]", f"<from:{config.dependency_file}:{column}>"))
        else:
            params.extend(("organization_ids[]",value) for value in _dependency_values(output_root,config.dependency_file,column)[:1000])
    params.extend([("page",str(page)),("per_page",config.values["per_page"])])
    return params


def _write_csv(path: Path, records: list[dict[str, Any]]) -> None:
    flattened=[flatten(record) for record in records]
    columns=[]; seen=set()
    for record in flattened:
        for key in record:
            if key not in seen:
                columns.append(key); seen.add(key)
    if not columns:
        columns=["no_results"]
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix(path.suffix+".tmp")
    with temp.open("w",newline="",encoding="utf-8-sig") as handle:
        writer=csv.DictWriter(handle,fieldnames=columns,extrasaction="ignore")
        writer.writeheader()
        writer.writerows(flattened)
    temp.replace(path)


def run_config(
    config: ApolloConfig,
    output_root: Path,
    *,
    api_key: str,
    dry_run: bool = False,
    client: HttpClient | None = None,
) -> dict[str, Any]:
    client=client or HttpClient()
    started=utc_now()
    pages=[]; all_records=[]
    for page in range(1,int(config.values["max_pages"])+1):
        params=build_params(config,page,output_root,allow_dependency_placeholder=dry_run)
        url=f"{config.values['endpoint']}?{urlencode(params,doseq=True)}"
        if dry_run:
            pages.append({"page":page,"url":url,"request": "not sent"})
            break
        payload=client.request_json("POST",url,headers={"x-api-key":api_key,"Cache-Control":"no-cache"},payload={},timeout=60)
        records=payload.get(config.values["result_key"],[]) if isinstance(payload,dict) else None
        if not isinstance(records,list):
            raise ProviderError(f"{config.name}: response key {config.values['result_key']!r} is not a list")
        all_records.extend(records)
        pages.append({"page":page,"records":len(records)})
        if len(records)<int(config.values["per_page"]):
            break
        time.sleep(0.5)
    output_path=output_root/config.output_file
    if not dry_run:
        _write_csv(output_path,all_records)
    manifest={
        "provider":"apollo","search_name":config.name,"config_file":config.path.name,
        "config_sha256":sha256_json(config.values),"started_at":started,"finished_at":utc_now(),
        "dry_run":dry_run,"pages":pages,"record_count":len(all_records),
        "output_file":str(output_path),"status":"dry_run" if dry_run else "succeeded",
    }
    write_json_atomic(output_root/"manifests"/f"{config.name}.json",manifest)
    return manifest


def load_manifest(path: Path) -> list[dict[str,str]]:
    with path.open("r",newline="",encoding="utf-8-sig") as handle:
        rows=[{k:(v or "").strip() for k,v in row.items()} for row in csv.DictReader(handle)]
    if not rows:
        raise ConfigurationError(f"{path}: empty Apollo run manifest")
    return sorted(rows,key=lambda row:int(row["run_order"]))


def _dependency_aliases(rows: list[dict[str, str]]) -> dict[str, str]:
    aliases: dict[str, str] = {}
    for row in rows:
        config_file = row["config_file"]
        aliases[config_file] = config_file
        if row.get("expected_output"):
            aliases[row["expected_output"]] = config_file
        if row.get("search_name"):
            aliases[row["search_name"]] = config_file
    return aliases


def dependency_levels(rows: list[dict[str,str]]) -> list[list[dict[str,str]]]:
    aliases = _dependency_aliases(rows)
    remaining={row["config_file"]:row for row in rows}
    completed=set(); levels=[]
    while remaining:
        ready=[]
        for name,row in remaining.items():
            raw_dep=row.get("depends_on","")
            dep=aliases.get(raw_dep,raw_dep) if raw_dep else ""
            if not dep or dep in completed:
                ready.append(row)
        if not ready:
            unresolved = {name: row.get("depends_on", "") for name, row in remaining.items()}
            raise ConfigurationError(f"Apollo run manifest contains a dependency cycle or unknown dependency: {unresolved}")
        levels.append(sorted(ready,key=lambda row:int(row["run_order"])))
        for row in ready:
            completed.add(row["config_file"]); remaining.pop(row["config_file"])
    return levels


def run_all(config_dir: Path, output_root: Path, *, api_key: str, dry_run: bool=False, workers: int=1) -> list[dict[str,Any]]:
    rows=load_manifest(config_dir/"00_run_manifest.csv")
    aliases = _dependency_aliases(rows)
    manifests=[]; failures=set()
    for level in dependency_levels(rows):
        runnable=[]
        for row in level:
            raw_dep=row.get("depends_on","")
            dep=aliases.get(raw_dep,raw_dep) if raw_dep else ""
            if dep and dep in failures:
                failures.add(row["config_file"])
                manifests.append({"search_name":row["search_name"],"status":"blocked","reason":f"dependency failed: {raw_dep}"})
            else:
                runnable.append(row)
        if not runnable:
            continue
        with ThreadPoolExecutor(max_workers=max(1,min(workers,len(runnable)))) as pool:
            futures={
                pool.submit(run_config,read_config(config_dir/row["config_file"]),output_root,api_key=api_key,dry_run=dry_run):row
                for row in runnable
            }
            for future in as_completed(futures):
                row=futures[future]
                try:
                    manifests.append(future.result())
                except Exception as exc:
                    failures.add(row["config_file"])
                    manifests.append({"search_name":row["search_name"],"status":"failed","error":str(exc)})
    return manifests


def require_api_key() -> str:
    key=os.getenv("APOLLO_API_KEY","").strip()
    if not key:
        raise ConfigurationError("APOLLO_API_KEY is not set")
    return key
