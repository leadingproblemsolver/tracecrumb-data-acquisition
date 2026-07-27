from __future__ import annotations

import hashlib
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from .common import valid_http_url, write_json_atomic, write_jsonl_atomic

ALLOWED_CATEGORIES = {
    "linkedin_post", "reddit_thread", "github_issue", "feature_request",
    "product_review", "incident_report", "architecture_article",
    "technical_talk", "repository",
}
BODY_KEYS = ["body", "text", "content", "description", "selftext", "markdown", "transcript", "reviewText", "readme"]
URL_KEYS = ["canonicalUrl", "canonical_url", "url", "link", "postUrl", "webUrl", "html_url", "videoUrl"]
TITLE_KEYS = ["title", "name", "headline", "subject"]
AUTHOR_KEYS = ["author", "authorName", "userName", "username", "creator"]
TIME_KEYS = ["publishedAt", "published_at", "createdAt", "created_at", "timestamp", "date", "uploadDate"]


def _walk(record: dict[str,Any], keys: Iterable[str]) -> Any:
    for key in keys:
        value=record.get(key)
        if value not in (None,"",[],{}):
            return value
    for nested_key in ("data","post","item","video","review","repository"):
        nested=record.get(nested_key)
        if isinstance(nested,dict):
            value=_walk(nested,keys)
            if value not in (None,"",[],{}):
                return value
    return ""


def _text(value: Any) -> str:
    if isinstance(value,str):
        return value.strip()
    if isinstance(value,list):
        return "\n".join(_text(item) for item in value if _text(item))
    if isinstance(value,dict):
        return "\n".join(_text(item) for item in value.values() if _text(item))
    return str(value).strip() if value is not None else ""


def _parse_time(value: str) -> bool:
    if not value:
        return False
    candidate=value.replace("Z","+00:00")
    try:
        datetime.fromisoformat(candidate)
        return True
    except ValueError:
        try:
            numeric=float(value)
            if numeric > 10_000_000_000:
                numeric /= 1000
            datetime.fromtimestamp(numeric)
            return True
        except (ValueError, OverflowError, OSError):
            return False


def normalize_record(raw: dict[str,Any], *, category: str, actor_id: str, query: str, batch_id: str, run_id: str, collected_at: str) -> dict[str,Any]:
    url=_text(_walk(raw,URL_KEYS))
    title=_text(_walk(raw,TITLE_KEYS))
    body=_text(_walk(raw,BODY_KEYS))
    author=_text(_walk(raw,AUTHOR_KEYS))
    published=_text(_walk(raw,TIME_KEYS))
    platform=(url.split("//",1)[-1].split("/",1)[0].lower() if valid_http_url(url) else "unknown")
    identity=url or f"{category}|{title}|{body[:500]}"
    record_id=hashlib.sha256(identity.encode("utf-8")).hexdigest()
    return {
        "record_id":record_id,
        "source":{
            "category":category,"platform":platform,"query":query,"actor_id":actor_id,
            "search_batch_id":batch_id,"actor_run_id":run_id,"canonical_url":url,
            "collected_at":collected_at,"published_at":published,
        },
        "document":{"title":title,"author":author,"body":body},
        "collection_quality":{},
        "acceptance_tests":{"passed":False,"failed_test_ids":[],"warnings":[]},
        "raw":raw,
    }


def evaluate(record: dict[str,Any], *, relevance_terms: list[str], minimum_body_chars: int=120) -> dict[str,Any]:
    source=record["source"]; doc=record["document"]
    category=source["category"]; url=source["canonical_url"]; body=doc["body"]; title=doc["title"]
    failed=[]; warnings=[]
    tests={
        "AT-001": category in ALLOWED_CATEGORIES,
        "AT-002": bool(source["platform"] and source["platform"]!="unknown"),
        "AT-003": bool(url),
        "AT-004": valid_http_url(url),
        "AT-005": bool(body),
        "AT-006": len(body)>=minimum_body_chars,
        "AT-007": bool(source["published_at"]),
        "AT-008": _parse_time(source["published_at"]),
        "AT-009": bool(title or doc["author"]),
        "AT-010": all(source.get(key) for key in ("actor_id","query","search_batch_id","actor_run_id")),
        "AT-011": not any(marker in body.lower() for marker in ("access denied","sign in to continue","enable javascript to continue","captcha")),
        "AT-012": True,
        "AT-013": any(term.lower() in f"{title}\n{body}".lower() for term in relevance_terms) if relevance_terms else True,
        "AT-014": _source_specific(category,record),
    }
    for test_id,passed in tests.items():
        if not passed:
            failed.append(test_id)
    if not source["published_at"]:
        warnings.append("Published timestamp missing; required by the default quality profile.")
    record["collection_quality"]={
        "access_status":"blocked" if "AT-011" in failed else "accessible",
        "content_completeness":"full" if len(body)>=minimum_body_chars else "incomplete",
        "relevance_basis":"keyword_match" if "AT-013" not in failed else "none",
    }
    record["acceptance_tests"]={"passed":not failed,"failed_test_ids":failed,"warnings":warnings}
    return record


def _source_specific(category: str, record: dict[str,Any]) -> bool:
    body=record["document"]["body"].lower(); raw=record["raw"]
    if category=="github_issue":
        return bool(_walk(raw,["repository","repositoryUrl","repo","repository_url"]))
    if category=="technical_talk":
        return "transcript" in raw or "transcript" in body or len(body)>=500
    if category=="repository":
        return bool(_walk(raw,["readme","README","description"]))
    if category=="product_review":
        return bool(_walk(raw,["reviewText","reviewId","id"]))
    if category=="feature_request":
        return any(term in body for term in ("feature","request","would like","please add","need"))
    if category=="incident_report":
        return any(term in body for term in ("incident","outage","timeline","root cause","postmortem"))
    if category=="architecture_article":
        return any(term in body for term in ("architecture","system design","scalability","distributed","reliability"))
    return True


def process_records(
    raw_records: list[dict[str,Any]], *, category: str, actor_id: str, query: str,
    batch_id: str, run_id: str, collected_at: str, storage_root: Path,
    relevance_terms: list[str], minimum_body_chars: int=120,
) -> dict[str,Any]:
    normalized=[]; accepted=[]; rejected=[]; duplicates=[]; seen_urls=set(); seen_ids=set()
    for raw in raw_records:
        record=evaluate(normalize_record(raw,category=category,actor_id=actor_id,query=query,batch_id=batch_id,run_id=run_id,collected_at=collected_at),relevance_terms=relevance_terms,minimum_body_chars=minimum_body_chars)
        url=record["source"]["canonical_url"]
        duplicate=(bool(url) and url in seen_urls) or record["record_id"] in seen_ids
        if duplicate:
            record["acceptance_tests"]["passed"]=False
            if "AT-012" not in record["acceptance_tests"]["failed_test_ids"]:
                record["acceptance_tests"]["failed_test_ids"].append("AT-012")
            duplicates.append(record)
        elif record["acceptance_tests"]["passed"]:
            accepted.append(record)
        else:
            rejected.append(record)
        normalized.append(record); seen_ids.add(record["record_id"])
        if url: seen_urls.add(url)
    category_root=lambda name: storage_root/name/category
    write_jsonl_atomic(category_root("05_normalized")/f"{batch_id}.jsonl",normalized)
    write_jsonl_atomic(category_root("06_accepted")/f"{batch_id}.jsonl",accepted)
    write_jsonl_atomic(category_root("07_rejected")/f"{batch_id}.jsonl",rejected)
    write_jsonl_atomic(category_root("08_duplicates")/f"{batch_id}.jsonl",duplicates)
    count=len(raw_records); rate=(len(accepted)/count if count else 0.0)
    report={
        "category":category,"batch_id":batch_id,"raw_count":count,"normalized_count":len(normalized),
        "accepted_count":len(accepted),"rejected_count":len(rejected),"duplicate_count":len(duplicates),
        "acceptance_rate":round(rate,4),"full_scale_gate_passed":rate>=0.70 and count>0,
        "failed_test_counts":_failure_counts(rejected+duplicates),
    }
    write_json_atomic(category_root("09_reports")/f"{batch_id}.json",report)
    return report


def _failure_counts(records: list[dict[str,Any]]) -> dict[str,int]:
    counts={}
    for record in records:
        for test_id in record["acceptance_tests"]["failed_test_ids"]:
            counts[test_id]=counts.get(test_id,0)+1
    return dict(sorted(counts.items()))
