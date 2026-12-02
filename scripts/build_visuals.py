"""Stable, source-grounded visual metadata for every new public reading.

This runs for each ingestion or enrichment update, not a fixed list of DOIs.
It deliberately does NOT infer a sample size, compute a statistic, draw an
effect-size chart, infer causation, or reproduce copyrighted paper figures.
"""
from __future__ import annotations
from copy import deepcopy
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import re
from urllib.parse import urlsplit
from article_art import canonical_identity
from editorial_source_reviews import editorial_note_digest
from verified_full_article_notes import note_digest

REVIEWED_KINDS = frozenset(("reviewed_comparison", "reviewed_sequence", "reviewed_model"))

REVIEWED_VISUALS = Path(__file__).resolve().parents[1] / "data/reviewed-visuals.json"


def visual_digest(visual: dict) -> str:
    body = {key: value for key, value in visual.items() if key != "review"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


@lru_cache(maxsize=1)
def reviewed_registry() -> dict:
    try:
        payload = json.loads(REVIEWED_VISUALS.read_text())
        if (isinstance(payload, dict) and payload.get("schema_version") == 1
                and isinstance(payload.get("visuals"), list)):
            return payload
    except (OSError, ValueError):
        pass
    return {}


def reviewed_visuals() -> list:
    return reviewed_registry().get("visuals", [])


def extracted_reading_digest(record: dict) -> str:
    """Identify the indexed article text and current reading checked by the visual editor."""
    analysis = record.get("analysis") or {}
    reading = record.get("reading") or {}
    if (record.get("kind") != "scholarly" or reading.get("level") != "full_text"
            or not safe_source_url(analysis.get("fulltext_url"))
            or not any(analysis.get(k) for k in ("methods", "results", "discussion"))):
        return ""
    # Re-fetching the same source on another day is not an editorial change.
    evidence = {k: v for k, v in analysis.items() if k != "extraction_date"}
    payload = [canonical_identity(record), evidence, reading]
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


def matches_reading(record: dict, visual: dict) -> bool:
    reading = record.get("reading") or {}
    source = visual["source"]
    if visual.get("doi"):
        if visual["doi"] != record.get("doi"):
            return False
    elif not visual.get("record_url") or visual["record_url"] != record.get("url"):
        return False
    if reading.get("original_summary"):
        return (visual["reading_id"] == reading.get("original_summary_id")
                and bool(re.fullmatch(r"[0-9a-f]{64}", source.get("sha256", "")))
                and all(source[key] == reading.get("source_" + key)
                        for key in ("url", "version", "sha256")))
    if visual["reading_id"] == "editorial-notes":
        editorial = record.get("source_review") or {}
        return (record.get("kind") == "nonacademic" and visual.get("record_url") == record.get("url")
                and editorial.get("source_checked") and source["url"] == editorial.get("source_url")
                and source["version"] == "checked_editorial_notes"
                and source.get("notes_sha256") == editorial.get("note_sha256") == editorial_note_digest(editorial))
    if visual["reading_id"] == "checked-extraction":
        analysis = record.get("analysis") or {}
        digest = extracted_reading_digest(record)
        return (bool(digest) and not record.get("verified_article_review")
                and source["version"] == "checked_indexed_full_text"
                and source.get("indexed_url") == analysis.get("fulltext_url")
                and safe_source_url(source["url"])
                and source.get("extraction_sha256") == digest)
    notes = record.get("verified_article_review") or {}
    return (visual["reading_id"] == "verified-notes" and notes.get("original_paraphrases_only")
            and notes.get("source_checked") and source["url"] == notes.get("fulltext_url")
            and source["version"] == notes.get("source_version")
            and source.get("notes_sha256") == notes.get("note_sha256") == note_digest(notes))


def safe_source_url(value) -> bool:
    if not isinstance(value, str) or any(c.isspace() for c in value):
        return False
    try:
        parsed = urlsplit(value)
        return bool(parsed.scheme == "https" and parsed.hostname
                    and not parsed.username and not parsed.password)
    except ValueError:
        return False


def text_field(value, limit) -> bool:
    return isinstance(value, str) and bool(compact(value, limit))


def valid_bar_chart(chart, rows, headers) -> bool:
    if not isinstance(chart, dict):
        return False
    columns = {"bar": 2, "grouped_bar": 3}.get(chart.get("kind"))
    if columns is None or len(headers) != columns:
        return False
    maximum = chart.get("maximum")
    if (type(maximum) not in (int, float) or not math.isfinite(maximum) or maximum <= 0
            or chart.get("minimum", 0) != 0
            or not text_field(chart.get("unit"), 60)):
        return False
    return len(rows) >= 2 and all(isinstance(value, str)
                                  and re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", value)
                                  and float(value) <= maximum
                                  for row in rows for value in row[1:])


def valid_nodes(nodes, minimum=2, maximum=6) -> bool:
    if not isinstance(nodes, list) or not minimum <= len(nodes) <= maximum:
        return False
    if not all(isinstance(node, dict)
               and isinstance(node.get("id"), str)
               and re.fullmatch(r"[a-z][a-z0-9-]{0,49}", node["id"])
               and text_field(node.get("title"), 80)
               and text_field(node.get("detail"), 220) for node in nodes):
        return False
    return len({node["id"] for node in nodes}) == len(nodes)


def valid_visual_structure(visual: dict) -> bool:
    kind = visual.get("kind")
    if kind == "reviewed_comparison":
        headers, rows = visual.get("headers"), visual.get("rows")
        if (not isinstance(headers, list) or not 2 <= len(headers) <= 4
                or not isinstance(rows, list) or not 1 <= len(rows) <= 6
                or not all(text_field(cell, 100) for cell in headers)
                or not all(isinstance(row, list) and len(row) == len(headers)
                           and all(text_field(cell, 180) for cell in row) for row in rows)):
            return False
        if visual.get("layout", "table") not in ("table", "cards"):
            return False
        if visual.get("layout") == "cards" and (not 2 <= len(rows) <= 4 or "chart" in visual):
            return False
        return "chart" not in visual or valid_bar_chart(visual["chart"], rows, headers)
    if kind == "reviewed_sequence":
        return (visual.get("basis") in ("study_procedure", "proposed_process")
                and valid_nodes(visual.get("steps"))
                and not any(key in visual for key in ("chart", "rows", "edges")))
    if kind == "reviewed_model":
        nodes, edges = visual.get("nodes"), visual.get("edges")
        if (visual.get("basis") != "proposed_model" or not valid_nodes(nodes, 3, 5)
                or not isinstance(edges, list) or not 2 <= len(edges) <= 6
                or any(key in visual for key in ("chart", "rows", "steps"))):
            return False
        identities = {node["id"] for node in nodes}
        pairs = []
        for edge in edges:
            if (not isinstance(edge, dict) or edge.get("from") not in identities
                    or edge.get("to") not in identities or edge["from"] == edge["to"]
                    or not text_field(edge.get("label"), 100)):
                return False
            pairs.append((edge["from"], edge["to"]))
        if len(set(pairs)) != len(pairs):
            return False
        # A detached idea cannot be smuggled into the diagram by listing it.
        reached = {nodes[0]["id"]}
        while True:
            expanded = reached | {node for pair in pairs if reached.intersection(pair) for node in pair}
            if expanded == reached:
                return reached == identities
            reached = expanded
    return False


def registered_for_record(record: dict, visual: dict) -> bool:
    if not isinstance(visual, dict):
        return False
    return bool((visual.get("doi") and visual["doi"] == record.get("doi"))
                or (not visual.get("doi") and visual.get("record_url")
                    and visual["record_url"] == record.get("url")))


def reviewed_visual(record: dict, candidates: list | None = None) -> dict | None:
    """Attach exactly one checked visual to the source version it describes.

    Content hashes detect later edits, not independent human review. All
    displays are original adaptations, and no value is inferred by the renderer.
    An ambiguous duplicate registry entry fails closed instead of winning by order.
    """
    registry = reviewed_visuals() if candidates is None else candidates
    if not isinstance(registry, list):
        return None
    matches = [v for v in registry if registered_for_record(record, v)]
    if len(matches) != 1:
        return None
    visual = matches[0]
    try:
        source, review = visual["source"], visual["review"]
        if (visual["kind"] not in REVIEWED_KINDS
                or not text_field(visual.get("id"), 100)
                or sum(isinstance(v, dict) and v.get("id") == visual["id"] for v in registry) != 1
                or not matches_reading(record, visual)
                or visual["rights"] != "original_factual_display_no_source_image"
                or review["kind"] != "ai_source_check"
                or review["status"] != "checked"
                or review["payload_sha256"] != visual_digest(visual)
                or not safe_source_url(source["url"])):
            return None
        if not all(text_field(visual.get(key), 600) for key in ("title", "description", "caption")):
            return None
        if not all(text_field(source.get(key), 200) for key in ("locator", "attribution")):
            return None
        return deepcopy(visual) if valid_visual_structure(visual) else None
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def compact(value: object, limit: int = 600) -> str:
    """Reject incomplete or boilerplate extracts rather than truncate claims."""
    text = " ".join(str(value or "").strip().split())
    if (not text or len(text) > limit or text.endswith("…") or
            text.endswith("...") or text.lower().startswith(("the source describes",
                "one interpretation is that", "plato's dialogues show that"))):
        return ""
    return text


def visual_spec(record: dict) -> dict:
    """Annotate one record with a safe visual type and source-derived facts.

    A topical image is still assigned by the website's shared image selector.
    This metadata controls additional study graphics only when real excerpts
    have survived the source-aware digest checks.
    """
    reading = record.get("reading") or {}
    checked = reviewed_visual(record)
    if checked:
        return checked
    if any(registered_for_record(record, visual) for visual in reviewed_visuals()):
        return {"kind": "illustration_only", "reason": "reviewed_visual_requires_recheck"}
    if reading.get("original_summary"):
        # Avoid mixing old DOI-specific/extracted graphics with a versioned summary.
        return {"kind": "illustration_only", "reason": "original_summary_has_separate_evidence_locators"}
    digest = reading.get("digest") or {}
    if record.get("kind") != "scholarly":
        return {"kind": "illustration_only", "reason": "nonempirical_or_commentary"}

    approach = compact(digest.get("approach"), 600)
    finding = compact(digest.get("finding"), 600)
    limitation = compact(digest.get("limitation"), 600)
    basis = "full_text" if reading.get("level") == "full_text" else "abstract"
    finding_source = digest.get("finding_source")
    if finding_source not in ("full_text", "abstract", "editorial"):
        finding = ""
    # Don't convert an unsupported research question into an apparent finding.
    if not approach and not finding:
        return {"kind": "illustration_only", "reason": "insufficient_indexed_evidence"}

    edited = digest.get("status") == "editorially_written_from_indexed_sections"
    blocks = []
    if approach:
        blocks.append({"label": "Research approach", "text": approach, "source": digest.get("approach_source") or ("editorial" if edited else basis)})
    if finding:
        blocks.append({"label": "Reported finding", "text": finding, "source": finding_source})
    if limitation:
        blocks.append({"label": "What remains uncertain", "text": limitation, "source": digest.get("limitation_source") or ("editorial" if edited else basis)})
    if not blocks:
        return {"kind": "illustration_only", "reason": "insufficient_indexed_evidence"}
    return {
        "kind": "evidence_snapshot" if finding else "research_design",
        "basis": basis,
        "status": "edited" if digest.get("status") == "editorially_written_from_indexed_sections" else "indexed",
        "finding_source": finding_source if finding else "none",
        "blocks": blocks,
    }


# Keep locators in the editorial queue. Captions and unverified numbers never go
# into a generated chart, and a fresh build reconsiders changed source text.
VISUAL_REFERENCE = re.compile(r"\b(?:supplementary\s+)?(?:tables?|fig(?:ure)?s?\.?)\s+S?\d+[a-z]?(?:\s*[–−-]\s*S?\d+[a-z]?)?", re.I)


def find_adaptation(record: dict) -> dict:
    """Identify a real source locator or a previously checked adaptation."""
    reading = record.get("reading") or {}
    notes = record.get("verified_article_review") or {}
    analysis = record.get("analysis") or {}
    source_url = (reading.get("source_url") or notes.get("fulltext_url")
                  or (record.get("source_review") or {}).get("source_url")
                  or analysis.get("fulltext_url") or record.get("url") or "")
    # visual_spec has already checked the actual registry against this version.
    visual = record.get("visual") or {}
    if visual.get("kind") in REVIEWED_KINDS and reviewed_visual(record, [visual]):
        chart = visual.get("chart") or {}
        format_name = ("sequence" if visual["kind"] == "reviewed_sequence"
                       else "concept_model" if visual["kind"] == "reviewed_model"
                       else "grouped_bar_chart" if chart.get("kind") == "grouped_bar"
                       else "bar_chart" if chart else "comparison_cards"
                       if visual.get("layout") == "cards" else "comparison_table")
        return {"status": "ready", "reason": "source_checked_adaptation",
                "format": format_name,
                "source_url": visual["source"]["url"], "locators": [visual["source"]["locator"]]}
    # A corrected reading must bring its previous adaptation back to review
    # even if the revised notes no longer mention the original table.
    for entry in reviewed_visuals():
        if registered_for_record(record, entry):
            previous_source = entry.get("source")
            locator = previous_source.get("locator") if isinstance(previous_source, dict) else None
            return {"status": "needs_review", "reason": "recheck_registered_adaptation",
                    "source_url": source_url,
                    "locators": [locator] if text_field(locator, 200) else []}

    sections = list(notes.get("source_sections") or [])
    editorial = record.get("source_review") or {}
    if editorial.get("source_checked") and editorial.get("reading_basis"):
        sections.append(editorial["reading_basis"])
    for field in (reading.get("evidence") or {}).values():
        if isinstance(field, list):
            sections.extend(entry.get("section") for entry in field if isinstance(entry, dict))
    sections = list(dict.fromkeys(s for s in sections if isinstance(s, str) and s.strip()))
    references = []
    for section in sections:
        references.extend(m.group() for m in VISUAL_REFERENCE.finditer(section))
    if not reading.get("original_summary") and not notes:
        for fig in analysis.get("figures") or []:
            if isinstance(fig, dict) and isinstance(fig.get("label"), str):
                references.extend(m.group() for m in VISUAL_REFERENCE.finditer(fig["label"]))
        for field in ("results", "methods", "discussion"):
            references.extend(m.group() for m in VISUAL_REFERENCE.finditer(analysis.get(field) or ""))

    if references and source_url:
        return {"status": "needs_review", "reason": "source_table_or_figure",
                "source_url": source_url, "locators": list(dict.fromkeys(references))[:6]}
    if sections and source_url:
        genre = record.get("reader_genre")
        if genre in ("conceptual", "proposal", "guide"):
            return {"status": "needs_review", "reason": "checked_explanation",
                    "format": "process_or_concept", "source_url": source_url,
                    "locators": sections[:3]}
        example_locs = [e["section"] for e in (reading.get("evidence") or {}).get("examples", [])
                        if isinstance(e, dict) and isinstance(e.get("section"), str)]
        example_text = ((reading.get("digest") or {}).get("longform") or {}).get("examples") or editorial.get("examples")
        if genre in ("reporting", "opinion", "analysis") and example_text:
            return {"status": "needs_review", "reason": "checked_examples", "format": "side_by_side",
                    "source_url": source_url, "locators": (example_locs or sections)[:3]}
        if (reading.get("reported_findings") or notes.get("results")) and re.search(
                r"\b(?:compar\w+|differ\w+|groups?|versus|whereas)\b",
                reading.get("findings") or notes.get("results") or "", re.I):
            return {"status": "needs_review", "reason": "comparison_in_checked_text",
                    "format": "comparison_table", "source_url": source_url, "locators": sections[:3]}
    return {"status": "text_only",
            "reason": "abstract_only" if reading.get("level") == "abstract" else "no_located_comparison"}


def visual_assessment(record: dict, decisions: dict | None = None) -> dict:
    """A prose-only decision applies to a particular candidate and source."""
    candidate = find_adaptation(record)
    if candidate["status"] != "needs_review":
        return candidate
    source_fields = ("reading", "source_review", "editorial_notes", "abstract_text")
    evidence = {key: record.get(key) for key in source_fields}
    analysis = record.get("analysis") or {}
    evidence["sections"] = {key: analysis.get(key)
                            for key in ("methods", "results", "discussion", "limitations", "figures")}
    if record.get("verified_article_review"):
        evidence["notes_sha256"] = note_digest(record["verified_article_review"])
    identity = canonical_identity(record)
    fingerprint = hashlib.sha256(json.dumps([identity, candidate, evidence], sort_keys=True,
                                             ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
    decisions = reviewed_registry().get("text_only", {}) if decisions is None else decisions
    decision = decisions.get(identity) if isinstance(decisions, dict) else None
    if (isinstance(decision, dict) and decision.get("source_fingerprint") == fingerprint
            and isinstance(decision.get("reason"), str) and compact(decision["reason"], 350)):
        return {**candidate, "source_fingerprint": fingerprint, "status": "text_only",
                "reason": "editor_selected_prose", "decision": decision["reason"]}
    return {**candidate, "source_fingerprint": fingerprint}
