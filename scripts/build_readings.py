"""Prepare source-specific reading cards from abstracts and licensed OA sections.

Extractive, provenance-labelled notes only. No generated numerical results, fabricated
methods, or LLM inference. Missing sections stay missing instead of generic prompts.
"""
import json,pathlib,re,html
from editorial_corrections import apply as apply_editorial_corrections
from news_quality import useful_description
from source_lineage import prepare
from original_readings import note_for
from reading_depth import has_article_sections
from verified_full_article_notes import apply as apply_verified_full_article_notes
ROOT=pathlib.Path(__file__).resolve().parents[1]
LIB=ROOT/"data/library.json"
STOP=("abstract unavailable","bibliographic metadata only","no abstract", "abstract not available")
METHOD=re.compile(r"\b(?:survey|interview|experiment|experimental|trial|randomi[sz]|sample (?:of|comprised)|participants (?:were|included|completed)|recruited|data (?:were|was) (?:collected|drawn|derived)|we collected|cross.sectional|longitudinal|meta.analysis|systematic review|literature review|qualitative|quantitative|mixed.methods|thematic analysis|regression|structural equation|focus groups|we tested|analy[sz]ed (?:data|responses)|using (?:data|a sample)|questionnaire|fMRI|content analysis)\b",re.I)
RESULT=re.compile(r"\b(?:results? (?:show(?:ed)?|suggest(?:ed)?|indicat(?:e|ed)|reveal(?:ed)?|demonstrat(?:e|ed)|found|support)|we (?:found|find|showed|observed)|our (?:results?|findings?|analysis) (?:show|suggest|indicat|reveal|demonstrat|found)|findings? (?:show|suggest|indicat|reveal|demonstrat)|(?:analysis|analyses) (?:found|revealed|showed)|(?:significant|statistically significant) (?:association|difference|effect|relationship)|was significantly|were significantly|is positively associated|are positively associated|is negatively associated|are negatively associated)\b",re.I)
AIM=re.compile(r"\b(?:aims? to|investigat|examines?|explores?|seeks? to|the purpose|we study|this (?:study|paper|article|research)|designed to|evaluate)\b",re.I)
LIMIT=re.compile(r"\b(?:limitations? (?:include|involve|are|of this|in this)|important limitation|limitations? of|we (?:acknowledge|recognize) (?:several|these|some) limitations?|cannot establish causal|caution is warranted|findings? (?:should|must) be interpreted with caution|generalizability (?:is|was) limited|further research is needed to)\b",re.I)
SAMPLE=re.compile(r"\b(?:n\s*=\s*(\d{2,6})|(\d{2,6})\s+(?:participants|students|respondents|workers|people|adults|adolescents|teachers|patients))\b",re.I)

def clean(s):return re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]+>"," ",s or ""))).strip()
def is_editorial(r):
    return r.get("research_type")=="editorial" or bool(re.match(r"^Editorial\s*:",r.get("title", ""),re.I))
def sentences(text):
    s=clean(text)
    # Do not split decimals or abbreviations into phantom findings.
    s=re.sub(r"\s+"," ",s)
    return [p.strip() for p in re.split(r"(?<=[.!?])\s+(?=[A-Z“(])",s) if len(p.strip())>=35]

def excerpt_from(sentences,rx,limit=400,exclude=None):
    matches=[]
    for p in sentences:
        if exclude and p in exclude:continue
        if rx.search(p):matches.append(p)
    if not matches:return ""
    joined=" ".join(matches[:2])
    if len(joined)>limit:
        joined=joined[:limit].rsplit(" ",1)[0].rstrip(" ,;")+ "…"
    return joined

def first_two(parts,limit=420):
    t=" ".join(parts[:2])
    if len(t)>limit:return t[:limit].rsplit(" ",1)[0]+"…"
    return t

def make_note(r):
    original=note_for(r)
    if original is not None:return original
    if r.get("kind")=="nonacademic":
        existing=r.get("reading")
        if existing and existing.get("overview") and (r.get("content_access")=="editorially_read_source" or r.get("source")!="Publisher RSS / Google News RSS" or useful_description(r.get("title"),existing.get("overview"),r.get("venue"))):
            return existing
        prose=clean(r.get("preview",""))
        if useful_description(r.get("title"),prose,r.get("venue")) and not any(s in prose.lower() for s in STOP):
            return {"level":"curated","provenance":r.get("venue","Publisher")+" supplied synopsis","overview":prose[:330],"methods":"","findings":"","limitations":"","sample":"","reported_findings":False,"notice":"Short publisher/editorial description, not an independently verified full-article analysis."}
        return {"level":"citation_only","provenance":"Publisher citation","overview":"","methods":"","findings":"","limitations":"","sample":"","reported_findings":False,"notice":"Source link and bibliographic metadata only."}
    src=clean(r.get("abstract_text"))
    if len(src)<90 and r.get("preview") and not any(w in r["preview"].lower() for w in STOP):
        src=clean(r["preview"])
    checked=r.get("verified_article_review") or {}
    full=checked or r.get("analysis") or {}
    conceptual=r.get("research_type")=="conceptual_framework"
    editorial=is_editorial(r)
    framework=r.get("framework_notes") or {}
    licensed=has_article_sections(r)
    if licensed:
        def section(name, excerpt_limit):
            text=clean(full.get(name))
            return text if full.get("original_paraphrases_only") else text[:excerpt_limit]
        approach=section("methods",1500)
        # Only the Results/Findings section can populate the reported-results field.
        # Discussion is interpretation and is kept separate to prevent overstating claims.
        results=section("results",3000)
        interpretation=section("discussion",1800)
        caveat=section("limitations",1000)
        abstract=src or clean(r.get("preview"))
        # A checked full-article account should not reopen with an abstract
        # fragment when the editor supplied an original source-grounded lead.
        reviewed_lead=clean(full.get("overview")) if full.get("original_paraphrases_only") else ""
        introduction=reviewed_lead or (first_two(sentences(abstract),410) if abstract else "")
        kind="Original full-article editorial reading" if full.get("original_paraphrases_only") else "Licensed full-text excerpts"
        provider=full.get("provenance") or "Europe PMC licensed full text"
    elif len(src)>=90:
        parts=sentences(src)
        introduction=excerpt_from(parts,AIM,380) or first_two(parts,380)
        # Select only sentences explicitly referring to study procedures/results.
        used={introduction}
        approach=excerpt_from(parts,METHOD,450)
        results=excerpt_from(parts,RESULT,520)
        interpretation=""
        caveat=excerpt_from(parts,LIMIT,360,exclude={approach,results})
        if approach and results and approach==results:approach=""
        if results and re.search(r"remains? (?:unclear|unknown|insufficiently understood)|little is known|this study aims|we hypothesi[sz]ed|prior studies",results,re.I):results=""
        kind="Abstract-derived research notes"
        provider=r.get("abstract_source") or r.get("source") or "Bibliographic abstract"
    elif r.get("curated") and r.get("preview") and not any(w in r["preview"].lower() for w in STOP):
        introduction=clean(r["preview"])[:420]
        approach=results=caveat=interpretation=""
        kind="Curated introductory synopsis"
        provider="Initial editorial reference list (not full-text verified)"
    else:
        return {"level":"citation_only","provenance":"Citation only","overview":"","methods":"","findings":"","limitations":"","sample":"","notice":"No accessible abstract or licensed text has been indexed for this record."}
    if editorial:
        # An editorial may discuss several older studies. Do not give it their
        # samples, methods or results, or reject its argument for lacking Results.
        approach="Editorial discussion of previously published work; no new empirical study."
        results=""
        argument=clean(full.get("discussion")) if licensed else src
        parts=sentences(argument)
        selected=[]
        for part in reversed(parts):
            if len(" ".join([part]+selected))>1800:break
            selected.insert(0,part)
            if len(selected)==4:break
        interpretation=" ".join(selected)
        caveat="Editorial interpretation of earlier publications, not a new empirical finding."
    if conceptual:
        approach=checked.get("methods") or framework.get("approach") or ""
        results=""  # A proposed framework cannot be counted as an observed result.
        interpretation=checked.get("discussion") or framework.get("idea") or ""
        caveat=checked.get("limitations") or framework.get("qualification") or ""
    # Samples appear only if literally stated in the source text, never inferred.
    sm=SAMPLE.search(approach or src)
    sample=sm.group(1) or sm.group(2) if sm else ""
    if sample and not METHOD.search(approach):sample=""  # Require an actual methodological context.
    if conceptual or editorial:sample=""
    has_finding=bool(results)
    return {
        "level":"full_text" if licensed else "abstract" if len(src)>=90 else "curated",
        "provenance":provider,
        "overview":introduction,
        "methods":approach,
        "findings":results,
        "interpretation":interpretation,
        "limitations":caveat,
        "sample":sample,
        "section_coverage":[key for key in ("methods","results","discussion","limitations") if full.get(key)] if licensed else [],
        "extraction_depth":"multi_section" if licensed and sum(bool(full.get(k)) for k in ("methods","results","discussion","limitations"))>=2 else "limited" if licensed else "abstract_only",
        "notice":("Full publisher article reviewed and paraphrased; no copied full-text passages are stored." if licensed and full.get("original_paraphrases_only") else
                  "Excerpts from licensed article sections; automatically selected, not independently reviewed." if licensed else
                  "Structured highlights selected from the source abstract; not an appraisal of the full paper." if len(src)>=90 else
                  "Initial topic synopsis, not a verified paper-level analysis."),
        "research_type":"editorial" if editorial else "conceptual_framework" if conceptual else r.get("research_type") or "unclassified",
        "reported_findings":has_finding
    }

def main():
    records=prepare(json.loads(LIB.read_text()))
    # Source-checked notes can supply a publisher-verified original date that
    # bibliographic intake lacked. Attach and persist that evidence before the
    # weekly window is frozen, not only later in the public projection.
    apply_verified_full_article_notes(records)
    counts={}
    for r in records:
        r["reading"]=make_note(r)
        k=r["reading"]["level"];counts[k]=counts.get(k,0)+1
    LIB.write_text(json.dumps(records,ensure_ascii=False,indent=2)+"\n")
    print("Reading cards:",counts)
if __name__=="__main__":main()

