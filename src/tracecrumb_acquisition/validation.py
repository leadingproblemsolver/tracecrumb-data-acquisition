from __future__ import annotations

import csv
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .apollo import load_manifest, read_config, dependency_levels
from .apify import load_actor_map, verify_actor
from .common import load_json


@dataclass
class ValidationReport:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    checks: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    def as_dict(self) -> dict[str,Any]:
        return {"ok":self.ok,"checks":self.checks,"warnings":self.warnings,"errors":self.errors}


def validate_repository(root: Path, *, live: bool=False) -> ValidationReport:
    report=ValidationReport()
    required=["pyproject.toml","README.md","configs/apollo/00_run_manifest.csv","configs/apify/actor_map.json","configs/apify/storage_contract.json"]
    for relative in required:
        if not (root/relative).exists(): report.errors.append(f"Missing required file: {relative}")
        else: report.checks.append(f"exists:{relative}")
    config_dir=root/"configs/apollo"
    try:
        rows=load_manifest(config_dir/"00_run_manifest.csv")
        dependency_levels(rows)
        for row in rows:
            read_config(config_dir/row["config_file"])
        report.checks.append(f"apollo_configs:{len(rows)}")
    except Exception as exc:
        report.errors.append(f"Apollo configuration invalid: {exc}")
    try:
        actor_map=load_actor_map(root/"configs/apify/actor_map.json")
        for entry in actor_map["categories"]:
            pilot=entry.get("pilot_input")
            template=entry.get("input_template")
            if pilot and not (root/"configs/apify/inputs"/pilot).exists():
                report.errors.append(f"Missing pilot input for {entry['category']}: {pilot}")
            if template and not (root/"configs/apify/templates"/template).exists():
                report.errors.append(f"Missing input template for {entry['category']}: {template}")
        report.checks.append(f"apify_categories:{len(actor_map['categories'])}")
        if live:
            actors=[]
            for entry in actor_map["categories"]:
                for key,value in entry.items():
                    if key.endswith("_actor") and isinstance(value,str): actors.append(value)
            unique_actors = sorted(set(actors))
            with ThreadPoolExecutor(max_workers=min(8, len(unique_actors) or 1)) as pool:
                futures = {pool.submit(verify_actor, actor): actor for actor in unique_actors}
                for future in as_completed(futures):
                    actor = futures[future]
                    try: future.result(); report.checks.append(f"actor_live:{actor}")
                    except Exception as exc: report.errors.append(f"Actor unavailable or unverifiable {actor}: {exc}")
        else:
            report.warnings.append("Community Apify Actor existence and input schemas were not live-verified; run `validate --live` before paid collection.")
    except Exception as exc:
        report.errors.append(f"Apify configuration invalid: {exc}")
    for path in (root/"configs/apify").rglob("*.json"):
        try: load_json(path)
        except Exception as exc: report.errors.append(str(exc))
    return report
