"""Build bounded editorial work from the current source-aware visual assessments.

The reading review register remains authoritative. This helper neither accepts
visuals nor admits articles: a pending graphic still needs a source check, and a
held article stays outside the published-work batch. There is no model call or
new factual interpretation in this module.
"""
from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
import datetime as dt
import hashlib
import json
from pathlib import Path
import re

from article_art import canonical_identity

ROOT = Path(__file__).resolve().parents[1]
STATUSES = ("ready", "needs_review", "text_only")
SUPPORTED_FORMATS = (
    "comparison_table", "comparison_cards", "bar_chart", "grouped_bar_chart", "study_procedure",
    "proposed_process", "proposed_model",
)
DEFAULT_LIMIT = 4
MAX_LIMIT = 12


def _digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    separators=(",", ":")).encode()).hexdigest()


def _utc(value=None) -> dt.datetime:
    if value is None:
        return dt.datetime.now(dt.timezone.utc)
    if isinstance(value, str):
        value = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if not isinstance(value, dt.datetime) or value.tzinfo is None:
        raise ValueError("Visual retry time must include an explicit timezone")
    return value.astimezone(dt.timezone.utc)


def _holds(state: dict | None) -> dict:
    if state is None:
        return {}
    if (not isinstance(state, dict) or state.get("version") != 1
            or not isinstance(state.get("holds"), dict)):
        raise ValueError("Visual work state must contain version 1 and a holds mapping")
    return state["holds"]


def _active_deferral(hold: object, fingerprint: str, now: dt.datetime) -> dict | None:
    # Missing, malformed or stale attempt metadata never hides a candidate.
    if (not isinstance(hold, dict) or not re.fullmatch(r"[a-f0-9]{64}", fingerprint)
            or hold.get("source_fingerprint") != fingerprint
            or not isinstance(hold.get("reason"), str) or not hold["reason"].strip()):
        return None
    try:
        retry = _utc(hold.get("retry_after")) if hold.get("retry_after") else None
    except (ValueError, TypeError):
        return None
    if retry is None or retry <= now:
        return None
    return {"source_fingerprint": fingerprint, "reason": hold["reason"],
            "retry_after": retry.isoformat().replace("+00:00", "Z")}


def _registry_index(registry: dict | None) -> dict:
    """Keep old records as review context, never as a source of acceptance."""
    if registry is None:
        return {}
    if not isinstance(registry, dict) or not isinstance(registry.get("visuals", []), list):
        raise ValueError("Visual registry must contain a visuals list")
    entries = {}
    for entry in registry.get("visuals", []):
        if not isinstance(entry, dict):
            continue
        if isinstance(entry.get("doi"), str) and entry["doi"]:
            identity = canonical_identity({"doi": entry["doi"]})
        elif isinstance(entry.get("record_url"), str) and entry["record_url"]:
            identity = canonical_identity({"url": entry["record_url"]})
        else:
            continue
        # Ambiguous entries cannot supply a preferred previous layout. The
        # actual source-aware validator, not this queue, decides acceptance.
        entries.setdefault(identity, []).append(entry)
    return {identity: values[0] for identity, values in entries.items() if len(values) == 1}


def format_suggestions(assessment: dict, previous: dict | None = None) -> list[str]:
    """Suggest supported presentation choices without inventing source facts."""
    hint = assessment.get("format")
    if hint in SUPPORTED_FORMATS:
        return [hint]
    if hint == "side_by_side":
        return ["comparison_cards", "comparison_table"]
    if hint == "process_or_concept":
        return ["proposed_process", "proposed_model"]
    if previous:
        kind = previous.get("kind")
        if kind == "reviewed_sequence":
            basis = previous.get("basis")
            if basis in ("study_procedure", "proposed_process"):
                return [basis]
        if kind == "reviewed_model":
            return ["proposed_model"]
        if kind == "reviewed_comparison":
            chart = previous.get("chart")
            if isinstance(chart, dict) and chart.get("kind") == "grouped_bar":
                return ["grouped_bar_chart", "comparison_table"]
            if isinstance(chart, dict) and chart.get("kind") == "bar":
                return ["bar_chart", "comparison_table"]
            return ["comparison_table", "comparison_cards"]
    # A figure mention alone tells us neither what was measured nor whether
    # the source contains numerical values. The worker must inspect it first.
    if assessment.get("reason") == "source_table_or_figure":
        return ["comparison_table", "bar_chart", "grouped_bar_chart", "study_procedure", "proposed_model"]
    return ["comparison_table", "comparison_cards"]


def _counts(rows: list[dict]) -> dict:
    counts = Counter(row["status"] for row in rows)
    return {"total": len(rows), **{status: counts[status] for status in STATUSES},
            "deferred": sum(bool(row.get("deferred")) for row in rows)}


def build_work_queue(review_report: dict, registry: dict | None = None,
                     weekly_ids=(), limit: int = DEFAULT_LIMIT,
                     state: dict | None = None, as_of=None) -> dict:
    """Return a deterministic worker packet from an already rebuilt register.

    Published and held candidates have separate batches. Within each, current
    edition records come first, then stale registered visuals, then newer source
    dates, with the canonical ID breaking ties. A registered visual cannot
    override a current needs_review or text_only assessment.
    """
    if type(limit) is not int or not 1 <= limit <= MAX_LIMIT:
        raise ValueError(f"Visual batch limit must be an integer from 1 to {MAX_LIMIT}")
    if not isinstance(review_report, dict) or not isinstance(review_report.get("articles"), dict):
        raise ValueError("Reading review register must contain an articles mapping")
    previous = _registry_index(registry)
    holds = _holds(state)
    now = _utc(as_of)
    weekly = set(weekly_ids)
    rows = []
    for identity, article in sorted(review_report["articles"].items()):
        if not isinstance(identity, str) or not isinstance(article, dict):
            raise ValueError("Invalid article in reading review register")
        assessment = article.get("visual")
        if not isinstance(assessment, dict) or assessment.get("status") not in STATUSES:
            raise ValueError(f"Invalid visual assessment for {identity}")
        row = {
            "id": identity,
            "title": article.get("title") or "",
            "source_date": article.get("source_date") or "",
            "published": article.get("published") is True,
            "current_week": identity in weekly,
            "status": assessment["status"],
            "reason": assessment.get("reason") or "",
            "source_url": assessment.get("source_url") or "",
            "source_fingerprint": assessment.get("source_fingerprint") or "",
            "locators": deepcopy(assessment.get("locators") or []),
        }
        if row["status"] == "needs_review":
            row["suggested_formats"] = format_suggestions(assessment, previous.get(identity))
            row["format_requires_source_review"] = True
            row["task"] = ("recheck_visual" if row["reason"] == "recheck_registered_adaptation"
                           else "assess_usefulness_and_prepare_visual")
            row["completion"] = (
                "Check the exact source passage; save a checked visual or a source-bound "
                "text_only reason. Leave unavailable evidence pending. Rebuild and verify "
                "the published reading before reporting completion."
            )
            deferred = _active_deferral(holds.get(identity), row["source_fingerprint"], now)
            if deferred:
                row["deferred"] = deferred
        rows.append(row)
    published = [row for row in rows if row["published"]]
    held = [row for row in rows if not row["published"]]

    def pending(batch):
        # Stable two-pass sorting retains ascending identity as the final tie.
        return sorted((row for row in batch if row["status"] == "needs_review" and not row.get("deferred")),
                      key=lambda row: (row["current_week"], row["task"] == "recheck_visual",
                                       row["source_date"]), reverse=True)

    public_pending = pending(published)
    held_pending = pending(held)
    packet = {
        "version": 1,
        "limit": limit,
        "counts": {"all": _counts(rows), "published": _counts(published), "held": _counts(held)},
        "pending_total": sum(row["status"] == "needs_review" for row in published),
        "available_total": len(public_pending),
        "remaining_after_batch": max(0, len(public_pending) - limit),
        "next": public_pending[:limit],
        "held": {
            "note": "These articles have not passed every publication gate. A visual cannot publish them.",
            "pending_total": sum(row["status"] == "needs_review" for row in held),
            "available_total": len(held_pending),
            "next": held_pending[:limit],
        },
        "statuses": {row["id"]: {"status": row["status"], "published": row["published"]} for row in rows},
        "deferred": [{"id": row["id"], "published": row["published"], **row["deferred"]}
                     for row in rows if row.get("deferred")],
        "supported_formats": list(SUPPORTED_FORMATS),
    }
    # Bind the entire current queue, not just the selected batch. No timestamps
    # means repeated builds of unchanged evidence produce identical bytes.
    packet["input_sha256"] = _digest({"articles": rows, "limit": limit})
    return packet


def edition_priority_ids(data_dir: Path | str, fallback_ids=None) -> set[str]:
    """Prefer the visible edition's cited sources; never change admission.

    A draft or coverage notice does not replace the priority of a source-backed
    published edition. Explicit IDs are the fresh rolling-discovery fallback
    used while build_public has not yet written public-weekly.json.
    """
    data_dir = Path(data_dir)
    featured_path = data_dir / "public-featured-issue.json"
    featured = json.loads(featured_path.read_text()) if featured_path.is_file() else {}
    if (isinstance(featured, dict) and featured.get("status") == "published"
            and featured.get("edition_format") != "coverage"):
        identities = {}
        for source in featured.get("sources", []):
            if not isinstance(source, dict) or not isinstance(source.get("id"), str):
                continue
            identity = source["id"]
            if identity.startswith("doi:") or re.fullmatch(r"10\.\d{4,9}/\S+", identity, re.I):
                identities[identity] = canonical_identity({"doi": identity})
            elif identity.startswith(("https://", "http://", "url:https://", "url:http://")):
                identities[identity] = canonical_identity({"url": identity.removeprefix("url:")})
        cited = set()
        sections = featured.get("signals", []) + featured.get("supplements", []) + [featured.get("tension", {})]
        for section in sections:
            if not isinstance(section, dict):
                continue
            references = list(section.get("source_ids") or [])
            references.extend(citation.get("source_id") for citation in section.get("citations", [])
                              if isinstance(citation, dict))
            cited.update(identities[identity] for identity in references
                         if isinstance(identity, str) and identity in identities)
        if cited:
            return cited
    if fallback_ids is not None:
        return set(fallback_ids)
    weekly_path = data_dir / "public-weekly.json"
    weekly = json.loads(weekly_path.read_text()) if weekly_path.is_file() else {}
    return {canonical_identity(record) for record in weekly.get("items", [])}


def write_work_queue(data_dir: Path | str, review_report: dict | None = None,
                     weekly_ids=None, limit: int = DEFAULT_LIMIT, as_of=None) -> dict:
    """Refresh worker input; explicit weekly_ids are a rolling-source fallback."""
    data_dir = Path(data_dir)
    if review_report is None:
        review_report = json.loads((data_dir / "reading-review.json").read_text())
    registry_path = data_dir / "reviewed-visuals.json"
    registry = json.loads(registry_path.read_text()) if registry_path.is_file() else None
    weekly_ids = edition_priority_ids(data_dir, weekly_ids)
    state_path = data_dir / "visual-work-state.json"
    state = json.loads(state_path.read_text()) if state_path.is_file() else None
    packet = build_work_queue(review_report, registry, weekly_ids, limit, state, as_of)
    destination = data_dir / "visual-work-queue.json"
    content = json.dumps(packet, ensure_ascii=False, indent=2) + "\n"
    if not destination.is_file() or destination.read_text() != content:
        destination.write_text(content)
    return packet


def record_deferral(data_dir: Path | str, identity: str, reason: str,
                    retry_after=None, as_of=None) -> dict:
    """Save an observed blocker against exactly the current source candidate."""
    data_dir = Path(data_dir)
    report = json.loads((data_dir / "reading-review.json").read_text())
    articles = report.get("articles") or {}
    assessment = (articles.get(identity) or {}).get("visual") or {}
    fingerprint = assessment.get("source_fingerprint") or ""
    if assessment.get("status") != "needs_review" or not re.fullmatch(r"[a-f0-9]{64}", fingerprint):
        raise ValueError("Only a current source-bound needs_review candidate can be deferred")
    if not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 350:
        raise ValueError("A visual deferral needs an observed blocker of at most 350 characters")
    now = _utc(as_of)
    retry = _utc(retry_after) if retry_after is not None else now + dt.timedelta(days=3)
    if retry <= now or retry > now + dt.timedelta(days=30):
        raise ValueError("Visual retry must be in the future and within 30 days")
    state_path = data_dir / "visual-work-state.json"
    previous = json.loads(state_path.read_text()) if state_path.is_file() else None
    # Prune removed sources and expired/stale attempts when recording work.
    # Reads do not rewrite checkpoint state or add meaningless checked_at churn.
    retained = {}
    for key, value in _holds(previous).items():
        current = (articles.get(key) or {}).get("visual") or {}
        if current.get("status") != "needs_review":
            continue
        active = _active_deferral(value, current.get("source_fingerprint") or "", now)
        if active:
            retained[key] = active
    retained[identity] = {"source_fingerprint": fingerprint, "reason": reason.strip(),
                          "retry_after": retry.isoformat().replace("+00:00", "Z")}
    state = {"version": 1, "holds": dict(sorted(retained.items()))}
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n")
    return state


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT,
                        help=f"Bound each work batch to 1–{MAX_LIMIT} articles (default: {DEFAULT_LIMIT})")
    parser.add_argument("--write", action="store_true", help="Also refresh data/visual-work-queue.json")
    parser.add_argument("--defer", metavar="CANONICAL_ID", help="Record a source-bound unavailable-evidence blocker")
    parser.add_argument("--reason", help="The observed blocker, required with --defer")
    parser.add_argument("--retry-after", help="Timezone-aware retry timestamp, default: three days from now")
    args = parser.parse_args(argv)
    if args.defer:
        if not args.reason:
            parser.error("--defer requires --reason")
        record_deferral(args.data_dir, args.defer, args.reason, args.retry_after)
    elif args.reason or args.retry_after:
        parser.error("--reason and --retry-after require --defer")
    if args.write:
        packet = write_work_queue(args.data_dir, limit=args.limit)
    else:
        report = json.loads((args.data_dir / "reading-review.json").read_text())
        registry_path = args.data_dir / "reviewed-visuals.json"
        registry = json.loads(registry_path.read_text()) if registry_path.is_file() else None
        state_path = args.data_dir / "visual-work-state.json"
        state = json.loads(state_path.read_text()) if state_path.is_file() else None
        packet = build_work_queue(report, registry, edition_priority_ids(args.data_dir),
                                  args.limit, state)
    # The persisted audit includes all article statuses. Workers receive only
    # counts, bounded work, and deferrals; --limit must not dump the full corpus.
    print(json.dumps({key: value for key, value in packet.items() if key != "statuses"},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
