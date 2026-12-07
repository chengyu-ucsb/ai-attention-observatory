"""Conservative, auditable quality screen for the public Observatory.

Venue reputation is a *discovery prior*, never an article-level quality claim.
Unverified, weak-fit and preprint items remain in the internal acquisition index
for later checking; no venue is labeled predatory by heuristic inference.
"""
from __future__ import annotations
import json
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parents[1]
RULES=ROOT/"data/venue-standards.json"

AI=re.compile(r"\b(?:generative(?:\s+artificial)?\s+ai|chatgpt|gpt[- ]based|genai|copilot|llms?|large language models?|artificial intelligence|ai[- ](?:assisted|based|powered|generated|enabled)|human[-– ]ai|\bAI\b)\b",re.I)
FOCUS=re.compile(r"(?:\battention\b|attentional|sustained focus|distraction|interruptions?|task[- ]switching|multitask|cognitive (?:offload|effort|engagement|load|control|autonomy|process|responsibility)|critical[- ]thinking|metacognit|self[- ]regulat|reasoning|human[-– ]ai collaboration|feedback uptake|cognitive dependency|ai dependenc|(?:learner|student|learning|study) engagement|(?:independent|unaided) performance|learning (?:strategy|strategies)|collaborative prompt|problem.solv|pedagogical scaffolding|digital well[- ]?being|digital distraction|attention economy|epistemic agency)",re.I)
# Specific human experiences that can surface under vocabulary outside the
# founding themes. A named human context keeps model benchmarks out.
HUMAN_EXPERIENCE = re.compile(
    r"\b(?:alert fatigue|vigilance|deskilling|work intensification|situation(?:al)? awareness|"
    r"skill retention|time perception|prospective memory|attentional tunneling|"
    r"reliance on (?:ai|llms?)|(?:ai|human) advice|trust ai assistants)\b", re.I)
EXPERIENCE_CONTEXT = re.compile(
    r"\b(?:clinicians?|nurses?|physicians?|doctors?|students?|workers?|employees?|"
    r"operators?|readers?|writers?|participants?|users?|people|humans?|pilots?|teachers?)\b", re.I)


def emerging_human_topic(text):
    return bool(HUMAN_EXPERIENCE.search(text) and EXPERIENCE_CONTEXT.search(text))


ADJACENT=re.compile(r"(?:attention|attentional|digital distraction|interruptions?|notification|task[- ]switching|multitask|focus|cognitive control|self[- ]regulat)",re.I)
ENGINEERING=re.compile(r"(?:cross[- ]attention|transformer|gru|tabtransformer|image recognition|object detection|satellite|convolutional|computer vision)",re.I)
PREPRINT=re.compile(r"(?:arxiv|research square|zenodo|osf|preprint|ssrn|ed.?arxiv)",re.I)
UNRESOLVED=re.compile(r"^(?:crossref|openalex|unknown|unavailable|repository|no venue|not available)$",re.I)
 
def normal(s):
    return re.sub(r"[^a-z0-9]+"," ",str(s or "").lower()).strip()

def standards():
    return json.loads(RULES.read_text(encoding="utf-8"))

def venue_class(venue,rules=None):
    rules=rules or standards()
    name=normal(venue)
    if not name or UNRESOLVED.match(name):
        return "unverified"
    if PREPRINT.search(name):
        return "preprint"
    for level in ("priority","specialist"):
        for names in (rules.get(level) or {}).values():
            if name in {normal(j) for j in names}:
                return level
    return "unverified"

def topic_class(record):
    title=str(record.get("title") or "")
    abstract=str(record.get("abstract_text") or "")
    checked = record.get("verified_article_review") or {}
    checked_valid = (record.get("source_review_status") == "editorially_checked_full_article"
            and checked.get("original_paraphrases_only") is True
            and bool(checked.get("note_sha256")))
    if checked_valid:
        abstract += " " + " ".join(str(checked.get(key) or "")
                                      for key in ("methods", "results", "discussion", "limitations"))
    # An institutional synthesis may provide a structured report rather than
    # an abstract. Its signed original reading carries the reviewed topic.
    if not abstract and record.get("research_type") == "research_synthesis":
        from original_readings import eligible
        note = record.get("original_reading") or {}
        if (note.get("source") or {}).get("version") == "published_institutional_report" and not note.get("article_screen") and eligible(note, record):
            summary = note["summary"]
            abstract = " ".join(summary.values())
            if (AI.search(title + " " + abstract) and EXPERIENCE_CONTEXT.search(abstract)
                    and re.search(r"\b(?:recall|retrieval|self-regulation|reasoning)\b", abstract, re.I)):
                return "direct"
    text=title+" "+abstract
    direct=bool(AI.search(text))
    emerging=emerging_human_topic(text)
    focused=bool(FOCUS.search(text))
    attention=bool(ADJACENT.search(text))
    # A code paper using 'cross-attention' is not human-attention research.
    if ENGINEERING.search(title) and not FOCUS.search(re.sub(r"cross[- ]attention", "", title, flags=re.I)) and not re.search(r"participants|students|users|human attention|human cognition",abstract,re.I):
        return "off_topic"
    if direct and emerging:
        return "direct"
    if direct and focused and (checked_valid or FOCUS.search(title) or (len(abstract)>160 and FOCUS.search(abstract))):
        return "direct"
    if not direct and attention and ADJACENT.search(title):
        return "adjacent"
    return "uncertain"

def screen(record,rules=None):
    if record.get("kind")!="scholarly":
        # Nonacademic screening belongs to the news-source authenticity check.
        return {"decision":"editorial","venue_level":"not_applicable","topic":"not_applicable","reason":"nonacademic"}
    venue=venue_class(record.get("venue"),rules)
    topic=topic_class(record)
    if topic=="off_topic":
        return {"decision":"hold","venue_level":venue,"topic":topic,"reason":"computational_attention_not_human_attention"}
    from checked_reading_types import is_preprint
    preprint = is_preprint(record, (record.get('original_reading') or {}).get('source') or {})
    if not preprint and record.get("research_type")=="conceptual_framework" and "editorially verified" in str(record.get("source") or "").lower():
        return {"decision":"include","venue_level":venue,"topic":"direct","reason":"verified_primary_conceptual_work"}
    if topic=="uncertain":
        return {"decision":"hold","venue_level":venue,"topic":topic,"reason":"topical_fit_needs_review"}
    if preprint:
        from original_readings import eligible
        if eligible(record.get('original_reading'), record):
            return {"decision":"include","venue_level":"preprint","topic":topic,
                    "reason":"article_screened_preprint_not_peer_reviewed"}
        return {"decision":"hold","venue_level":venue,"topic":topic,"reason":"preprint_requires_article_screen"}
    if (venue == "unverified" and record.get("research_type") == "research_synthesis"
            and record.get("doi") and topic == "direct"):
        from original_readings import eligible
        note = record.get("original_reading") or {}
        source = note.get("source") or {}
        if (source.get("version") == "published_institutional_report"
                and source.get("source_doi") == record["doi"] and eligible(note, record)):
            return {"decision":"include","venue_level":"institutional_report","topic":topic,
                    "reason":"source_checked_institutional_research_synthesis"}
    if venue=="unverified":
        return {"decision":"hold","venue_level":venue,"topic":topic,"reason":"publication_venue_unverified"}
    return {"decision":"include","venue_level":venue,"topic":topic,"reason":"field_venue_and_explicit_relevance"}


# Private intake is not article approval. Keep this separate from screen(): a
# machine reading may investigate a relevant preprint before editorial review.
PRIVATE_HUMAN_FOCUS = re.compile(
    r"\b(?:(?:human|student|learner|epistemic) agency|"
    r"cognitive (?:atrophy|autonomy|dependency)|"
    r"(?:human|student|learner) (?:attention|metacognit\w*|critical thinking))\b", re.I)
PRIVATE_TITLE_FOCUS = re.compile(
    r"\b(?:attention|attentional|distraction|critical thinking|metacognit\w*|"
    r"self[- ]regulat\w*|cognitive (?:offload\w*|effort|engagement|autonomy)|"
    r"learning (?:engagement|strategies|strategy))\b", re.I)
HUMAN_CONTEXT = re.compile(r"\b(?:humans?|students?|learners?|participants?|users?|people)\b", re.I)


def private_reading_eligibility(record, public_screen=None):
    """Conservative metadata intake; never mutate or return public approval."""
    public_screen = public_screen if public_screen is not None else screen(record)
    if record.get('kind') != 'scholarly':
        return 'nonacademic_intake'
    if public_screen.get('decision') == 'include':
        return 'public_screen_included'
    venue = venue_class(record.get('venue'))
    if venue == 'unverified':
        return 'skip_unverified_venue'
    if topic_class(record) == 'off_topic':
        return 'skip_off_topic'
    text = str(record.get('title') or '') + ' ' + str(record.get('abstract_text') or '')
    if (AI.search(text) and (emerging_human_topic(text) or PRIVATE_HUMAN_FOCUS.search(text)
            or (HUMAN_CONTEXT.search(str(record.get('title') or ''))
                and PRIVATE_TITLE_FOCUS.search(str(record.get('title') or ''))))):
        return 'human_ai_topic_for_private_review'
    return 'skip_no_explicit_human_topic'
