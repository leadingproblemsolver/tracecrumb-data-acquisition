from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import sys
from pathlib import Path

from .apollo import read_config, require_api_key, run_all, run_config
from .apify import category_entry, choose_actor, load_actor_map, require_token, run_actor, verify_actor
from .common import load_json, read_json_records, utc_now
from .errors import TraceCrumbError
from .quality import process_records
from .validation import validate_repository


def _root(value: str | None) -> Path:
    return Path(value or ".").resolve()


def _print(value: object) -> None:
    print(json.dumps(value,ensure_ascii=False,indent=2,default=str))


def build_parser() -> argparse.ArgumentParser:
    parser=argparse.ArgumentParser(prog="tracecrumb-acquire",description="TraceCrumb acquisition, provenance, and quality pipeline")
    parser.add_argument("--root",help="Repository root (default: current directory)")
    sub=parser.add_subparsers(dest="command",required=True)

    validate=sub.add_parser("validate",help="Validate repository configuration")
    validate.add_argument("--live",action="store_true",help="Verify public Apify Actor metadata over the network")

    doctor=sub.add_parser("doctor",help="Check credentials and operational prerequisites")

    apollo=sub.add_parser("apollo",help="Run Apollo searches")
    apollo_sub=apollo.add_subparsers(dest="apollo_command",required=True)
    arun=apollo_sub.add_parser("run")
    group=arun.add_mutually_exclusive_group(required=True)
    group.add_argument("--all",action="store_true")
    group.add_argument("--config",help="Config CSV filename")
    arun.add_argument("--output-root",default="var/apollo")
    arun.add_argument("--dry-run",action="store_true")
    arun.add_argument("--workers",type=int,default=1)

    apify=sub.add_parser("apify",help="Run or verify Apify Actors")
    apify_sub=apify.add_subparsers(dest="apify_command",required=True)
    verify=apify_sub.add_parser("verify-actors")
    run=apify_sub.add_parser("run")
    run.add_argument("--category",required=True)
    run.add_argument("--input",help="Actor input JSON; uses configured pilot input when available")
    run.add_argument("--actor-role",choices=["primary","backup","discovery","enrichment","extraction","transcript","repository","discussion"])
    run.add_argument("--actor-id",help="Override actor map")
    run.add_argument("--batch-id",required=True)
    run.add_argument("--query",required=True)
    run.add_argument("--storage-root",default="var/acquisition")
    run.add_argument("--target-items",type=int,default=10)
    run.add_argument("--max-cost-usd",type=float,default=5.0)
    run.add_argument("--dry-run",action="store_true")

    process=sub.add_parser("process",help="Normalize, deduplicate, and quality-gate raw JSON/JSONL")
    process.add_argument("--category",required=True)
    process.add_argument("--input",required=True)
    process.add_argument("--actor-id",required=True)
    process.add_argument("--batch-id",required=True)
    process.add_argument("--run-id",required=True)
    process.add_argument("--query",required=True)
    process.add_argument("--storage-root",default="var/acquisition")
    process.add_argument("--minimum-body-chars",type=int,default=120)
    process.add_argument("--relevance-term",action="append",dest="terms")
    return parser


def main(argv: list[str] | None=None) -> int:
    args=build_parser().parse_args(argv)
    root=_root(args.root)
    try:
        if args.command=="validate":
            report=validate_repository(root,live=args.live); _print(report.as_dict()); return 0 if report.ok else 1
        if args.command=="doctor":
            report=validate_repository(root,live=False)
            value=report.as_dict(); value["credentials"]={
                "APOLLO_API_KEY":bool(os.getenv("APOLLO_API_KEY","" ).strip()),
                "APIFY_TOKEN":bool(os.getenv("APIFY_TOKEN","" ).strip()),
            }
            _print(value); return 0 if report.ok else 1
        if args.command=="apollo":
            config_dir=root/"configs/apollo"; output=(root/args.output_root).resolve()
            key="DRY_RUN" if args.dry_run else require_api_key()
            if args.all:
                results=run_all(config_dir,output,api_key=key,dry_run=args.dry_run,workers=args.workers)
                _print(results); return 1 if any(item.get("status") in {"failed","blocked"} for item in results) else 0
            result=run_config(read_config(config_dir/args.config),output,api_key=key,dry_run=args.dry_run)
            _print(result); return 0
        if args.command=="apify" and args.apify_command=="verify-actors":
            actor_map=load_actor_map(root/"configs/apify/actor_map.json"); results=[]
            actors=[]
            for entry in actor_map["categories"]:
                actors.extend(value for key,value in entry.items() if key.endswith("_actor") and isinstance(value,str))
            unique_actors=sorted(set(actors))
            with ThreadPoolExecutor(max_workers=min(8,len(unique_actors) or 1)) as pool:
                futures={pool.submit(verify_actor,actor):actor for actor in unique_actors}
                for future in as_completed(futures):
                    actor=futures[future]
                    try: results.append(future.result())
                    except Exception as exc: results.append({"actor_id":actor,"exists":False,"error":str(exc)})
            results.sort(key=lambda item:item["actor_id"])
            _print(results); return 1 if any(not item["exists"] for item in results) else 0
        if args.command=="apify" and args.apify_command=="run":
            actor_map=load_actor_map(root/"configs/apify/actor_map.json"); entry=category_entry(actor_map,args.category)
            actor_role=args.actor_role or entry.get("default_actor_role","primary")
            actor=args.actor_id or choose_actor(entry,actor_role)
            input_path=Path(args.input).resolve() if args.input else None
            if input_path is None:
                configured=entry.get("pilot_input")
                if not configured:
                    raise TraceCrumbError(f"{args.category} requires --input because only a template is provided")
                input_path=root/"configs/apify/inputs"/configured
            actor_input=load_json(input_path)
            if not isinstance(actor_input,dict): raise TraceCrumbError("Actor input must be a JSON object")
            token="DRY_RUN" if args.dry_run else require_token()
            result=run_actor(actor_id=actor,actor_input=actor_input,category=args.category,batch_id=args.batch_id,query=args.query,storage_root=(root/args.storage_root).resolve(),token=token,target_items=args.target_items,max_cost_usd=args.max_cost_usd,dry_run=args.dry_run)
            _print(result); return 0
        if args.command=="process":
            records=read_json_records(Path(args.input).resolve())
            terms=args.terms or ["incident","on-call","reliability","postmortem","outage","debugging","runbook","alert","root cause","platform"]
            report=process_records(records,category=args.category,actor_id=args.actor_id,query=args.query,batch_id=args.batch_id,run_id=args.run_id,collected_at=utc_now(),storage_root=(root/args.storage_root).resolve(),relevance_terms=terms,minimum_body_chars=args.minimum_body_chars)
            _print(report); return 0 if report["full_scale_gate_passed"] else 3
        raise TraceCrumbError("Unsupported command")
    except (TraceCrumbError,ValueError,OSError,json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}",file=sys.stderr); return 2
