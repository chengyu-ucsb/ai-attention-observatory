"""Publish a reading-first projection. Citation-only metadata NEVER enters the website.

The internal index (data/library.json) is retained for acquisition and retry.
The public website, news feed, metrics, and recommended items use only this projection.
"""
from __future__ import annotations
import datetime as dt
import json
from collections import Counter
from pathlib import Path
from condense_readings import annotate, machine_research_account
from build_visuals import extracted_reading_digest, visual_spec, visual_assessment
from visual_work_queue import write_work_queue
from article_art import canonical_identity
from plain_reading import prepare_plain_reading
from article_art_queue import attach_persistent_art as attach_art
from search_plan import source_class
from verified_full_article_notes import apply as apply_checked_sections
from reading_depth import depth_audit, has_article_sections, has_machine_sections
from reading_headlines import accepted_heading, headline_decision, headline_register, reader_genre, review_item
from source_lineage import prepare
from build_readings import make_note, is_editorial
from editorial_corrections import apply as apply_editorial_corrections
from source_quality import screen as screen_source
from news_quality import commentary_topic, substantive_article
from editorial_source_reviews import apply as apply_source_reviews
from original_readings import apply as apply_original_readings, eligible as original_eligible, public_record
from collection_window import previous_week, weekly_eligible, window_metadata
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"data"

def readable(record):
    if (record.get("reading") or {}).get("original_summary"):
        return original_eligible(record.get("original_reading"),record)
    reading=record.get("reading") or {}
    level=reading.get("level")
    if level=="citation_only":return False
    if record.get("kind")=="scholarly":
        if level=="full_text":
            return has_article_sections(record) or bool(reading.get("machine_account")
                and reading["machine_account"]==machine_research_account(record))
        # Scholarly sources must contain real abstract text, not title-based synopsis.
        return level=="abstract" and len(record.get("abstract_text") or "")>=90
    # Nonacademic descriptions and editorial annotations can be used if attributable
    # to the publisher or an editorial summary, not headline-only metadata.
    return (level in ("curated","abstract","full_text") or (level=="source_preview" and record.get("companion_to"))) and bool(reading.get("overview") or (record.get("editorial_notes") or {}).get("argument"))

def record_id(x):
    return (x.get("doi") or "").lower() or x.get("url") or x.get("title") or ""

def editorial_shelf(weekly, canonical, minimum=8, max_items=12):
    """Keep dated editions strictly inside their original-publication week.

    Legacy undated fixtures retain their old fallback for compatibility. Real
    dated editions never pad a thin week with older contextual readings.
    """
    from compose_issue import evidence

    run=weekly.get('run') or {}
    window=run.get('publication_window') or (window_metadata(run['date']) if run.get('date') else None)
    if window:
        start,end=previous_week(weekly['run']['date'])
        if window.get('from')!=start.isoformat() or window.get('to')!=end.isoformat() or window.get('timezone')!='UTC':
            raise ValueError('Weekly publication window does not match the previous completed UTC week')
        if any(not weekly_eligible(x,start,end) for x in weekly['items']):
            raise ValueError('Out-of-window source cannot enter the weekly editorial shelf')
        return {**weekly,'run':{**weekly['run'],
            'publication_window':window,
            'publication_week_source_count':len(weekly['items']),
            'context_source_count':0,
            'editorial_selection_note':'Only sources originally published in the previous completed UTC week; no older context padding.'},
            'items':[{**x,'editorial_role':'publication_week'} for x in weekly['items']]}

    # Offline projection tests may have an undated fixture. Real discovery
    # always supplies a dated run; undated inputs retain only their own items.
    raw_date=(weekly.get('run') or {}).get('date')
    date=dt.date.fromisoformat(raw_date) if raw_date else None
    primary=list(weekly['items'])
    seen={record_id(x) for x in primary}
    extra=[]
    eligible_count=len(evidence(primary))
    if eligible_count<4 and date is not None:
        cutoff=(date-dt.timedelta(days=28)).isoformat()
        candidates=[x for x in canonical if (
            record_id(x) not in seen
            and cutoff<=x.get('first_seen','')<=date.isoformat()
            and not x.get('historical_backfill')
            and bool(evidence([x]))
        )]
        # Prefer substantive AI-specific readings, direct full text, and recent discovery.
        candidates.sort(key=lambda x: (
            x.get('source_group')=='AI-specific',
            (x.get('reading') or {}).get('level')=='full_text',
            x.get('first_seen',''),
            x.get('published','')
        ), reverse=True)
        for item in candidates:
            if len(primary)+len(extra)>=max_items or eligible_count>=minimum:
                break
            marked={**item,'editorial_role':'previously_indexed_context'}
            extra.append(marked)
            eligible_count+=1
    packet={**weekly,'run':{**weekly['run'],
        'newly_indexed_source_count':len(primary),
        'context_source_count':len(extra),
        'editorial_selection_note':(
            'New collection-week readings plus explicitly marked earlier source-backed context. '
            'Context is not newly discovered or newly published material.'
        ) if extra else 'New collection-week readings only.'},
        'items':[{**x,'editorial_role':'collection_week'} for x in primary]+extra}
    return packet


def build():
    all_records=prepare(apply_source_reviews(apply_editorial_corrections(json.loads((DATA/"library.json").read_text()))))
    apply_checked_sections(all_records)
    apply_original_readings(all_records)
    headlines_path = DATA / "reading-headlines.json"
    headlines = json.loads(headlines_path.read_text()) if headlines_path.exists() else headline_register()
    leads_path = DATA / "plain-reading-leads.json"
    leads = json.loads(leads_path.read_text()) if leads_path.is_file() else {}
    reading_reviews = {}
    selected=[]
    pending=[]
    headline_queue=[]
    held=Counter()
    for source in all_records:
        source=public_record(source)
        stale_editorial=(source.get("kind")=="scholarly" and is_editorial(source)
                         and source.get("reading",{}).get("research_type")!="editorial"
                         and not source.get("reading",{}).get("original_summary"))
        # Recompute scholarly cards from their current evidence on every build.
        # Existing full-text labels and digests may predate corrected extraction
        # or removal of a review. make_note preserves accepted original readings.
        if source.get("kind")=="scholarly" or source.get("verified_article_review") or not source.get("reading") or stale_editorial or (source.get("research_type")=="conceptual_framework" and source.get("reading",{}).get("research_type")!="conceptual_framework"):
            source["reading"]=make_note(source)
        if source.get("kind")=="scholarly":
            quality=screen_source(source)
            if quality["decision"]!="include":
                held[quality["reason"]]+=1
                continue
        else:
            quality={"decision":"include","venue_level":"editorial","reason":"reviewed_full_article_or_documentation"}
        if (source.get("kind")=="nonacademic" and (source.get("reading") or {}).get("level")=="source_preview"
                and (source.get("deep_analysis") or {}).get("source_depth")=="source_html"):
            source["reading"]["level"]="curated"
        published=annotate(source)
        if published.get("kind")=="nonacademic" and not (original_eligible(published.get("original_reading"), published) or substantive_article(published)):
            # Keep a minimal locator so bookmarks remain useful. It must never
            # appear as a source-backed analysis in the featured/library lists.
            held["journalism_awaiting_full_article_reading"]+=1
            pending.append({"kind":"nonacademic","url":source.get("url"),"title":source.get("title"),
                            "venue":source.get("venue"),"published":source.get("published"),
                            "source_quality":{"decision":"awaiting_full_article_reading"},
                            "reason":"No article-based analysis has passed the source-depth checks."})
            continue
        if published.get("kind")=="nonacademic":
            topic=commentary_topic(published)
            if not topic:
                held["commentary_outside_editorial_scope"]+=1
                continue
            quality["topic"]=topic
        if not readable(published):
            held["insufficient_source_text"]+=1
            continue
        # Archive, companions, hand-checked notes and weekly additions all enter
        # here. Review only source-eligible text, including readings awaiting a
        # headline or cover. These presentation passes cannot admit a record.
        published["reader_genre"] = reader_genre(published)
        published["visual"] = visual_spec(published)
        # Derive this receipt afresh, only after the registered adaptation
        # passes source validation. The compact reader omits raw extraction metadata.
        published.pop("visual_extraction_receipt", None)
        if published["visual"].get("reading_id") == "checked-extraction":
            published["visual_extraction_receipt"] = {
                "sha256": extracted_reading_digest(published),
                "indexed_url": published["analysis"]["fulltext_url"],
                "source_url": published["visual"]["source"]["url"],
            }
        plain = prepare_plain_reading(published, leads)
        published["plain_reading"] = plain
        reading_reviews[canonical_identity(published)] = {
            "title": published.get("title", ""),
            "source_date": published.get("published") or "",
            "summary": {key: plain[key] for key in ("status", "reason", "basis_sha256")},
            "visual": visual_assessment(published),
        }
        heading = headline_decision(published, headlines)
        if heading["status"] == "review_needed":
            headline_queue.append(review_item(published, heading))
            if published.get("companion_to") and published.get("companion_verified_via"):
                # A verified companion is a source link on its parent. Preserve
                # that relationship even while its own display title is edited.
                venue = published.get("venue") or ""
                heading["headline"] = accepted_heading(f"Read the article in {venue}") if venue else ""
                heading["headline"] = heading["headline"] or "Read the companion article"
            else:
                held["heading_awaiting_editorial_review"] += 1
                continue
        published["display_headline"] = heading["headline"]
        published["source_quality"]=quality
        published["source_group"]=source_class(source, editorial_topic=quality.get("topic") if source.get("kind")=="nonacademic" else None)
        selected.append(published)
    (DATA/"headline-review-queue.json").write_text(json.dumps(
        {"version":1,"items":headline_queue},ensure_ascii=False,indent=2)+"\n")
    # Evaluate every otherwise-admitted record before filtering the public card
    # and weekly projections. A pending artwork job cannot admit its own source.
    art_root=DATA.parent if DATA.name=="data" else DATA
    eligible_count=len(selected)
    selected=attach_art(selected,root=art_root,manifest=DATA/"article-art-overrides.json",
                        state_path=DATA/"article-art-state.json",previous_public=DATA/"public-library.json",
                        commissioned_only=True)
    if len(selected)<eligible_count:
        held["awaiting_commissioned_cover"]=eligible_count-len(selected)
    selection_ids={record_id(x) for x in selected}
    canonical=[x for x in selected if not x.get("companion_to")]
    by_id={record_id(x):x for x in canonical}
    week=json.loads((DATA/"weekly.json").read_text())
    if week.get("run",{}).get("date"):
        week["run"].setdefault("publication_window",window_metadata(week["run"]["date"]))
    week["items"]=apply_source_reviews(apply_editorial_corrections(week.get("items",[])))
    # Weekly source entries are snapshots and may be older than the final enrichment.
    # A linked explainer brings its original paper into this week's reading set,
    # but does not count as a second independent scholarly contribution.
    wanted=set()
    for incoming in week.get("items",[]):
        linked=incoming.get("companion_to")
        if not linked:
            source=next((x for x in selected if record_id(x)==record_id(incoming)),None)
            linked=(source or {}).get("companion_to")
        original=linked if linked in by_id else record_id(incoming)
        wanted.add(original)
    items=[x for x in canonical if record_id(x) in wanted]
    if (week.get('run') or {}).get('publication_window'):
        start,end=previous_week(week['run']['date'])
        # A current explainer must not pull its older original paper into the new-publication set.
        items=[x for x in items if weekly_eligible(x,start,end)]
    items.sort(key=lambda x:(x.get("published") or "",x.get("first_seen") or ""),reverse=True)
    run=dict(week.get("run") or {})
    run["total"]=len(canonical)
    run["reading_eligible_count"]=len(canonical)
    run["companion_count"]=len(selected)-len(canonical)
    run["full_text_count"]=sum(x.get("reading",{}).get("level")=="full_text" for x in canonical)
    run["original_summary_count"]=sum(bool(x.get("reading",{}).get("original_summary")) for x in canonical)
    run["machine_sections_count"]=sum(has_machine_sections(x) for x in canonical)
    run["abstract_count"]=sum(x.get("reading",{}).get("level")=="abstract" for x in canonical)
    run["ai_specific_count"]=sum(x["source_group"]=="AI-specific" for x in canonical)
    run["historical_foundations_count"]=sum(x["source_group"].startswith(("Earlier","Historical")) for x in canonical)
    # Never use unverified records in visitor-facing counts.
    run.pop("candidates",None)
    run["last_seven_days"]=len(items)
    projected={"run":run,"items":items}
    public_ids = {canonical_identity(record) for record in selected}
    weekly_ids = {canonical_identity(record) for record in items}
    for key, review in reading_reviews.items():
        review["published"] = key in public_ids
    counts = {field: dict(sorted(Counter(row[field]["status"] for row in reading_reviews.values()).items()))
              for field in ("summary", "visual")}
    ordered = sorted(sorted(reading_reviews), key=lambda key: (
        key in weekly_ids, reading_reviews[key]["source_date"]), reverse=True)
    review_report = {"version": 1, "total": len(reading_reviews), "counts": counts,
                     "pending": {field: [key for key in ordered if reading_reviews[key][field]["status"] == "needs_review"]
                                 for field in ("summary", "visual")},
                     "articles": dict(sorted(reading_reviews.items()))}
    (DATA / "reading-review.json").write_text(json.dumps(review_report, ensure_ascii=False, indent=2) + "\n")
    # Prefer citations in the published featured edition. The fresh rolling
    # IDs are a fallback because public-weekly is written below this call.
    # The queue only orders this exact review register; it never admits a source.
    write_work_queue(DATA, review_report=review_report, weekly_ids=weekly_ids)
    (DATA/"source-quality-audit.json").write_text(json.dumps({
        "version":1,
        "internal_scholarly_total":sum(x.get("kind")=="scholarly" for x in all_records),
        "reading_depth":depth_audit(canonical),
        "public_scholarly_total":sum(x.get("kind")=="scholarly" for x in canonical),
        "journalism_awaiting_reading":len(pending),
        "withheld_by_reason":dict(sorted(held.items())),
        "priority_venues":sum(x.get("source_quality",{}).get("venue_level")=="priority" for x in canonical),
        "specialist_venues":sum(x.get("source_quality",{}).get("venue_level")=="specialist" for x in canonical),
        "note":"Screening is a venue/relevance triage, not peer-review verification or a journal-impact-factor judgment."
    },ensure_ascii=False,indent=2)+"\n")
    (DATA/"public-pending-sources.json").write_text(json.dumps(pending,ensure_ascii=False,indent=2)+"\n")
    (DATA/"public-library.json").write_text(json.dumps(selected,ensure_ascii=False,indent=2)+"\n")
    (DATA/"public-weekly.json").write_text(json.dumps(projected,ensure_ascii=False,indent=2)+"\n")
    editorial=editorial_shelf(projected,canonical)
    (DATA/"editorial-weekly.json").write_text(json.dumps(editorial,ensure_ascii=False,indent=2)+"\n")
    assert all(readable(r) for r in selected)
    assert len(selection_ids)==len({record_id(x) for x in selected})
    print(json.dumps({"public_readable":len(selected),"private_index_only":len(all_records)-len(selected),"weekly_readable":len(items),"context_readings":len(editorial["items"])-len(items),"fulltext":run["full_text_count"]}))
    return selected,projected

if __name__=="__main__":build()

