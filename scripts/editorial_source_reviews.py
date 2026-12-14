"""Apply a small, sourced library of original public-article readings.

A source review is not a copied article, a source excerpt, or an automatically
generated claim. The publisher URL remains canonical, while the article that
was actually read (including an attributed republication) is recorded.
"""
from __future__ import annotations
import datetime as dt
import json
import hashlib
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
PATH=ROOT/"data/editorial-source-readings.json"
REQUIRED=("thesis","reasoning","examples","tension","implications","open_question",
          "qualification","reading_basis","source_url","source_checked")

def editorial_note_digest(review):
    fields = REQUIRED + ("source_relation", "secondary_verification_url", "evidence_scope")
    body = {key: review.get(key) for key in fields}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False,
                                    separators=(",", ":")).encode()).hexdigest()


INTAKE_REQUIRED=("published","venue","lane","format","source_type")
INTAKE_SOURCE_TYPES={"journalism","opinion","policy","analysis"}


def merge_source_checked_records(records,config=None,today=None):
    """Admit exact, independently checked publisher metadata without a feed.

    The research audit alone is never intake. A source review must carry an
    explicit intake block, complete article analysis, and a publisher date.
    """
    config=config if config is not None else json.loads(PATH.read_text(encoding="utf-8"))
    today=today or dt.datetime.now(dt.timezone.utc).date()
    known={str(record.get("url") or "") for record in records}
    added=0
    for source in config.get("entries",[]):
        url=str(source.get("url") or "")
        intake=source.get("intake")
        if url in known or not isinstance(intake,dict):
            continue
        if not all(isinstance(source.get(k),str) and source[k].strip() for k in REQUIRED):
            continue
        if not all(isinstance(intake.get(k),str) and intake[k].strip() for k in INTAKE_REQUIRED):
            continue
        if not url.startswith("https://") or source.get("source_url") != url:
            continue
        if intake["source_type"] not in INTAKE_SOURCE_TYPES:
            continue
        try:
            published=dt.date.fromisoformat(intake["published"])
            checked=dt.date.fromisoformat(source["source_checked"])
        except (TypeError,ValueError):
            continue
        if published>checked or published>today:
            continue
        record={
            "title":source.get("title") or "",
            "authors":[source.get("author")] if source.get("author") else [],
            "published":published.isoformat(),"venue":intake["venue"],"doi":"",
            "url":url,"preview":"Independently checked editorial reading.",
            "kind":"nonacademic","lane":intake["lane"],
            "relation":"Nonacademic reporting / commentary",
            "evidence":"Complete original source independently reviewed",
            "source":"Manual source-checked editorial intake",
            "format":intake["format"],"source_type":intake["source_type"],
            "source_type_basis":"manual_source_checked",
            "publication_date_provenance":{
                "basis":"editor_verified_original_publication_date",
                "raw":published.isoformat(),"date":published.isoformat(),
                "timezone":"UTC","source_url":url,
                "checked_on":source["source_checked"],
                "independently_verified":True,
            },
            "discovery_provenance":{
                "method":"manual_source_checked_intake",
                "checked_at":source["source_checked"],
                "source_url":url,
            },
            "first_seen":source["source_checked"],
            "content_access":"editorially_read_source",
            "reading":{
                "level":"curated","provenance":"Independent editorial review",
                "overview":source["thesis"],"methods":"",
                "findings":"","limitations":source["qualification"],
                "sample":"","reported_findings":False,
                "notice":"Source-checked argument or reporting; not an empirical result unless explicitly described.",
            },
        }
        records.append(record)
        known.add(url)
        added+=1
    return added


def apply(records,config=None):
    config=config if config is not None else json.loads(PATH.read_text(encoding="utf-8"))
    index={str(entry.get("url") or ""):entry for entry in config.get("entries",[])}
    for record in records:
        source=index.get(record.get("url") or "")
        if not source or record.get("kind")!="nonacademic":
            continue
        if not all(isinstance(source.get(k),str) and source[k].strip() for k in REQUIRED):
            continue
        if not source["source_url"].startswith("https://"):
            continue
        # Preserves original URL and RSS metadata; only adds independent
        # analytical fields and explicit independent verification provenance.
        record["source_review"]={key:source[key] for key in REQUIRED}
        record["source_review"]["source_relation"]=source.get("source_relation","")
        record["source_review"]["secondary_verification_url"]=source.get("secondary_verification_url","")
        record["source_review"]["evidence_scope"]=source.get("evidence_scope","")
        record["source_review"]["note_sha256"] = editorial_note_digest(record["source_review"])
        record["editorial_takeaway"]=source.get("takeaway") or source.get("thesis") or ""
        reading=record.setdefault("reading",{})
        if reading.get("level") in (None,"citation_only","source_preview"):
            reading["level"]="curated"
        reading.update({
            "provenance":"Independent editorial review",
            "overview":source["thesis"],"methods":"",
            "findings":"","limitations":source["qualification"],
            "sample":"","reported_findings":False,
        })
        record["content_access"]="editorially_read_source"
        record["source_checked"]=source["source_checked"]
    return records
