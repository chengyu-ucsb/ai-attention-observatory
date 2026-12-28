"""Bound local-model references to supplied text before applying editorial gates.

Choosing a real passage prevents transcription errors; it does not establish
that the passage supports a claim. The normal fidelity review still applies.
"""
from __future__ import annotations

import re
import unicodedata
from reading_headlines import genre_label, reader_genre, reader_headline

# llama.cpp translates patterns directly to grammar character classes. A
# negated digit class alone also admits JSON quotes and backslashes, allowing
# the model to swallow object delimiters and emit malformed multi-object JSON.
QUALITATIVE_PROSE = {'type': 'string', 'pattern': r'^[^0-9"\\\x00-\x1f]*$'}


def prose_words(minimum, maximum):
    word = r'[^0-9"\\\x00-\x1f ]+'
    return {'type': 'string', 'pattern': '^' + word + '( ' + word + '){' + str(minimum-1) + ',' + str(maximum-1) + '}$'}


def normalize_digits(text):
    """Canonicalize decimal typography before value checks, never change values."""
    return ''.join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text)

def strict_object(properties):
    return {'type': 'object', 'properties': properties,
            'required': list(properties), 'additionalProperties': False}


def source_options(source, limit=20):
    """Offer short exact spans spread across findings, design and limitations."""
    if limit < 2:
        raise ValueError('At least two evidence options must be allowed')
    candidates, seen = [], set()
    for sentence in re.split(r'\n+|(?<=[.!?])\s+', source['evidence']):
        words = list(re.finditer(r'\w+', sentence))
        for start in range(0, len(words) - 4, 8):
            end = min(start + 10, len(words))
            quote = sentence[words[start].start():words[end - 1].end()]
            normalized = ' '.join(re.findall(r'\w+', quote.casefold()))
            if 5 <= len(normalized.split()) <= 12 and normalized not in seen:
                seen.add(normalized)
                candidates.append(quote)
    if not candidates:
        raise ValueError('Source has no usable evidence passages: ' + source['key'])
    if len(candidates) > limit:
        candidates = [candidates[round(i * (len(candidates) - 1) / (limit - 1))]
                      for i in range(limit)]
    return {f"{source['key']}-A{i:02d}": quote for i, quote in enumerate(candidates, 1)}


def with_evidence_options(sources):
    return [{**source, 'evidence_options': source_options(source)} for source in sources]


def integrated_paragraph_schema(sources, *, maximum_paragraphs=3):
    """Every public sentence retains its factual or interpretive source scope."""
    keys = [source['key'] for source in sources]
    sentence = strict_object({
        'text': prose_words(5, 45),
        'kind': {'type': 'string', 'enum': ['evidence', 'synthesis', 'question']},
        'keys': {'type': 'array', 'minItems': 1, 'maxItems': min(3, len(keys)),
                 'uniqueItems': True, 'items': {'type': 'string', 'enum': keys}},
    })
    return {'type': 'array', 'minItems': 1, 'maxItems': maximum_paragraphs,
            'items': strict_object({'sentences': {
                'type': 'array', 'minItems': 2, 'maxItems': 6, 'items': sentence}})}


def plan_response_schema(sources):
    prose = QUALITATIVE_PROSE
    keys = [source['key'] for source in sources]
    theme = strict_object({
        'short': prose, 'title': prose,
        'question': prose_words(6, 35),
        'relationship': {'type': 'string', 'enum': ['complement', 'qualify', 'challenge', 'distinguish', 'focused']},
        'editorial_value': prose_words(10, 45),
        'comparison_boundary': prose_words(8, 45),
        'keys': {'type': 'array', 'minItems': 1, 'maxItems': min(3, len(keys)),
                 'uniqueItems': True, 'items': {'type': 'string', 'enum': keys}},
        'source_roles': {'type': 'array', 'minItems': 1, 'maxItems': min(3, len(keys)),
            'items': strict_object({'key': {'type': 'string', 'enum': keys},
                                    'role': prose_words(8, 30)})},
    })
    return strict_object({'themes': {'type': 'array', 'minItems': 1, 'maxItems': 4, 'items': theme}})


def section_response_schema(sources):
    # Source notes stay in the evidence packet. Public paragraphs follow the
    # comparison, with explicit sentence bindings instead of source-by-source blocks.
    prose = QUALITATIVE_PROSE
    return strict_object({
        'short': prose,
        'title': prose,
        'paragraphs': integrated_paragraph_schema(sources),
        'citations': strict_object({source['key']: prose for source in sources}),
        'evidence': strict_object({source['key']: {'type': 'string', 'enum': list(source_options(source))}
                                   for source in sources}),
    })


def validate_claim_bindings(section, allowed_keys=None):
    """Reject missing, altered or partial mappings before any source review."""
    bindings = section.get('claim_bindings')
    if not isinstance(bindings, list) or not bindings:
        raise ValueError('Integrated prose needs an explicit binding for every sentence')
    texts, used = [], set()
    for binding in bindings:
        if not isinstance(binding, dict) or set(binding) != {'text', 'kind', 'keys'}:
            raise ValueError('Each claim binding needs text, kind and source keys')
        text, kind, keys = binding['text'], binding['kind'], binding['keys']
        if not isinstance(text, str) or len(text.split()) < 5:
            raise ValueError('Each bound sentence needs substantive text')
        if re.search(r'\bS\d+\b', text):
            raise ValueError('Source keys belong in bindings, not public prose')
        if kind not in ('evidence', 'synthesis', 'question'):
            raise ValueError('Distinguish source evidence, editorial synthesis and questions')
        if (not isinstance(keys, list) or not 1 <= len(keys) <= 3
                or any(not isinstance(key, str) for key in keys) or len(set(keys)) != len(keys)):
            raise ValueError('Claim source keys must be distinct and explicit')
        if kind == 'evidence' and len(keys) != 1:
            raise ValueError('Bind a source-specific factual sentence to exactly one source')
        if allowed_keys is not None and not set(keys) <= set(allowed_keys):
            raise ValueError('A claim refers to an ineligible source')
        texts.append(text); used.update(keys)
    if ' '.join(' '.join(texts).split()) != ' '.join(section.get('text', '').split()):
        raise ValueError('Claim bindings must cover the complete public text in order')
    return used


def resolve_integrated_paragraphs(section, sources, *, require_all=True):
    """Flatten authored paragraphs without adding claims or source introductions."""
    result = dict(section)
    if any(name in result for name in ('text', 'source_notes', 'comparison', 'claim_bindings')):
        raise ValueError('Do not mix integrated paragraphs with legacy prose fields')
    paragraphs = result.pop('paragraphs')
    if not isinstance(paragraphs, list) or not 1 <= len(paragraphs) <= 3:
        raise ValueError('Use one to three integrated paragraphs')
    texts, bindings = [], []
    for paragraph in paragraphs:
        if not isinstance(paragraph, dict) or set(paragraph) != {'sentences'}:
            raise ValueError('Each paragraph needs its ordered sentences')
        sentences = paragraph['sentences']
        if not isinstance(sentences, list) or not 2 <= len(sentences) <= 6:
            raise ValueError('Develop a paragraph with two to six bound sentences')
        current = []
        for sentence in sentences:
            if not isinstance(sentence, dict) or not isinstance(sentence.get('text'), str):
                raise ValueError('Each sentence needs its text and explicit source scope')
            binding = {**sentence, 'text': normalize_digits(sentence['text'].strip())}
            bindings.append(binding); current.append(binding['text'])
        texts.append(' '.join(current))
    result['text'] = '\n\n'.join(texts)
    result['claim_bindings'] = bindings
    allowed = [source['key'] for source in sources]
    used = validate_claim_bindings(result, allowed)
    if require_all and used != set(allowed):
        raise ValueError('Every selected source must contribute to the public comparison')
    citations = result.get('citations')
    if isinstance(citations, dict):
        exact_keys(citations, used, 'Integrated citations')
        citations = [{'key': key, 'text': phrase} for key, phrase in citations.items()]
    if (not isinstance(citations, list) or any(not isinstance(c, dict) for c in citations)
            or {c.get('key') for c in citations} != used
            or len(citations) != len(used)
            or any(not isinstance(c.get('text'), str) or not c['text'].strip() for c in citations)):
        raise ValueError('Link each contributing source with an explicit citation span')
    for citation in citations:
        if not any(citation['text'] in binding['text'] and citation['key'] in binding['keys']
                   for binding in bindings):
            raise ValueError('Citation span must identify a claim bound to that same source')
    result['citations'] = citations
    return result


def depth_label(source):
    """Labels describe the actual packet, never inferred study quality."""
    parts = []
    if source.get('kind') and reader_genre(source) in {'reporting','analysis','opinion','editorial','guide','commentary'}:
        parts.append(genre_label(source) + '.')
    if source.get('level') == 'abstract':
        parts.append('Abstract-based account.')
    return ' '.join(parts) + ' ' if parts else ''


def source_labels(sources):
    labels = {}
    for source in sources:
        authors = source.get('authors') or []
        labels[source['key']] = (authors[0] + (' and colleagues' if len(authors) > 1 else '')
                                 if authors and isinstance(authors[0], str) else source.get('attributed_to') or reader_headline(source))
    for source in sources:
        if list(labels.values()).count(labels[source['key']]) > 1:
            labels[source['key']] = source['title']
    return labels


def exact_keys(value, keys, label):
    if set(value) != set(keys):
        raise ValueError(label + ' must cover exactly the supplied sources or criteria')


def select(options, choice, label):
    if not isinstance(choice, str) or choice not in options:
        raise ValueError('Unknown ' + label + ': ' + str(choice))
    return options[choice]


def resolve_section_references(section, sources):
    """Resolve only explicit choices; never add a missing source or anchor.

    Existing array-shaped drafts remain subject to the original validators.
    """
    result = dict(section)
    keys = [source['key'] for source in sources]
    if 'paragraphs' in result:
        result = resolve_integrated_paragraphs(result, sources)
    notes = result.get('source_notes')
    if notes is not None:
        if not isinstance(notes, dict) or 'text' in result or 'citations' in result:
            raise ValueError('Supply source_notes and comparison, without a separate text or citations field')
        exact_keys(notes, keys, 'Source notes')
        if any(not isinstance(note, str) or len(note.split()) < 30 for note in notes.values()):
            raise ValueError('Each supplied source needs its own substantive paragraph of at least 30 words')
        comparison = result.get('comparison')
        if not isinstance(comparison, str) or len(comparison.split()) < 25:
            raise ValueError('Explain the connection or open question in at least 25 words')
        labels = source_labels(sources)
        # The model explicitly assigns each paragraph to a required source key.
        # Render that assignment as a named link; never infer a missing citation
        # from the prose or invent a missing source's contribution.
        result['text'] = '\n\n'.join(labels[source['key']] + ': ' + depth_label(source)
                                    + normalize_digits(notes[source['key']].strip()) for source in sources)
        result['text'] += '\n\n' + normalize_digits(comparison.strip())
        # Link the explicit paragraph label, including its delimiter. Repeated
        # author names elsewhere in the prose are not duplicate citation links.
        result['citations'] = [{'key': key, 'text': labels[key] + ':'} for key in keys]
        result.pop('source_notes'); result.pop('comparison')
    citations = result.get('citations')
    if isinstance(citations, dict):
        exact_keys(citations, keys, 'Citations')
        if any(not isinstance(text, str) for text in citations.values()):
            raise ValueError('Citation phrases must be strings')
        result['citations'] = [{'key': key, 'text': citations[key]} for key in keys]
    anchors = result.get('evidence')
    if isinstance(anchors, dict):
        exact_keys(anchors, keys, 'Evidence')
        result['evidence'] = [
            {'key': source['key'], 'quote': select(source_options(source), anchors[source['key']],
                                                  'evidence option for ' + source['key'])}
            for source in sources]
    return result


def draft_passages(draft):
    sections = draft.get('signals', []) + [draft.get('tension', {})]
    fields = [draft.get(key, '') for key in ('headline', 'deck', 'letter', 'closer')]
    fields += [draft.get('experiment', {}).get(key, '') for key in ('title', 'text')]
    fields += [section.get(key, '') for section in sections for key in ('title', 'text')]
    passages = list(dict.fromkeys(
        sentence.strip() for field in fields
        for sentence in re.split(r'\n+|(?<=[.!?])\s+', field)
        if len(sentence.strip()) >= 12))
    return {f'D{i:03d}': passage for i, passage in enumerate(passages, 1)}


def cited_sources(draft, packet):
    keys = {anchor['key'] for section in draft['signals'] + [draft['tension']]
            for anchor in section['evidence']}
    sources = [source for source in packet if source['key'] in keys]
    if {source['key'] for source in sources} != keys:
        raise ValueError('Draft cites unknown sources')
    return sources


def source_claims(draft, source):
    """Bind the critic to every paragraph attributed to a source.

    The critic must not select a harmless heading instead of the claim that
    needs checking. Legacy drafts without paragraph labels use the whole
    cited section, which is deliberately conservative.
    """
    claims = []
    for section in draft['signals'] + [draft['tension']]:
        if source['key'] not in {a['key'] for a in section['evidence']}:
            continue
        text = section.get('text', '')
        if 'claim_bindings' in section:
            validate_claim_bindings(section, {a['key'] for a in section['evidence']})
            claims.extend(binding['text'] for binding in section['claim_bindings']
                          if source['key'] in binding['keys'])
            continue
        citations = [c for c in section.get('citations', []) if c.get('text')]
        own = [c['text'] for c in citations if c.get('key') == source['key']
               or c.get('source') == source['title']]
        if not any(phrase in text for phrase in own):
            claims.append(text)
            continue
        # Assign a multi-source section's shared comparison to each source,
        # while keeping single-source discussion prompts distinct from findings.
        shared = len({a['key'] for a in section['evidence']}) > 1
        for paragraph in text.split('\n\n'):
            if (any(phrase in paragraph for phrase in own)
                    or (shared and not any(c['text'] in paragraph for c in citations))):
                claims.append(paragraph)
    return '\n\n'.join(dict.fromkeys(claims))


def reason_schema(minimum=8):
    # Bound words in the decoder as well as checking after decoding. Unlike
    # an unrestricted negated class, this cannot swallow JSON delimiters.
    word = r'[^"\\\x00-\x1f ]+'
    return {'type': 'string', 'pattern': '^' + word + '( ' + word + '){' + str(minimum-1) + ',}$'}


def review_response_schema(draft, packet, criteria):
    passages = list(draft_passages(draft))
    return strict_object({
        'review_protocol': {'type': 'integer', 'enum': [2]},
        'decision': {'type': 'string', 'enum': ['pass', 'revise']},
        'revision_targets': {'type': 'array', 'uniqueItems': True,
            'items': {'type': 'string', 'enum': ['frame'] +
                      ['theme:' + str(i + 1) for i in range(len(draft.get('signals', [])))]}},
        'checks': strict_object({criterion: strict_object({
            'pass': {'type': 'boolean'}, 'reason': reason_schema(),
            'example_id': {'type': 'string', 'enum': passages},
        }) for criterion in criteria}),
        'source_checks': strict_object({source['key']: strict_object({
            'anchor_id': {'type': 'string', 'enum': list(source_options(source))},
            'supported': {'type': 'boolean'},
            'reason': reason_schema(12),
        }) for source in cited_sources(draft, packet)}),
        'issues': {'type': 'array', 'items': {'type': 'string'}},
    })


def resolve_review_references(review, draft, packet, criteria):
    result = dict(review)
    passages = draft_passages(draft)
    checks = result.get('checks')
    if isinstance(checks, dict):
        exact_keys(checks, criteria, 'Review checks')
        result['checks'] = [{
            'criterion': criterion, 'pass': checks[criterion]['pass'],
            'reason': checks[criterion]['reason'],
            'example': select(passages, checks[criterion]['example_id'], 'draft passage'),
        } for criterion in criteria]
    checks = result.get('source_checks')
    if isinstance(checks, dict):
        sources = cited_sources(draft, packet)
        exact_keys(checks, [source['key'] for source in sources], 'Source checks')
        result['source_checks'] = [{
            'key': source['key'],
            'quote': select(source_options(source), checks[source['key']]['anchor_id'],
                            'evidence option for ' + source['key']),
            'claim': (source_claims(draft, source) if result.get('review_protocol') == 2 else
                      select(passages, checks[source['key']]['claim_id'], 'draft claim')),
            'supported': checks[source['key']]['supported'],
            **({'reason': checks[source['key']]['reason']} if result.get('review_protocol') == 2 else {}),
        } for source in sources]
    return result


def frame_response_schema(sources):
    prose = QUALITATIVE_PROSE
    return strict_object({
        'headline': prose_words(5, 15), 'deck': prose_words(20, 45), 'letter': prose_words(75, 120),
        'tension': strict_object({
            'title': prose,
            'paragraphs': integrated_paragraph_schema(sources, maximum_paragraphs=2),
            'citations': {'type': 'array', 'minItems': 1, 'maxItems': min(3, len(sources)),
                'items': strict_object({'key': {'type': 'string', 'enum': [s['key'] for s in sources]},
                                       'text': prose})},
        }),
        'experiment': strict_object({'title': prose_words(3, 12), 'text': prose_words(20, 50)}),
        'closer': prose_words(10, 35),
        'glossary': {'type': 'array', 'maxItems': 5,
                    'items': strict_object({'term': prose, 'definition': prose})},
    })


def resolve_frame_references(frame, sources):
    """Expand explicitly cited keys only; never infer attribution from prose."""
    from copy import deepcopy
    result = deepcopy(frame)
    tension = result.get('tension', {})
    if 'paragraphs' in tension:
        result['tension'] = resolve_integrated_paragraphs(tension, sources, require_all=False)
        return result
    labels = source_labels(sources)
    if 'source_notes' in tension:
        notes = tension.pop('source_notes')
        question = tension.pop('question')
        if isinstance(notes, list):
            if not 1 <= len(notes) <= 3:
                raise ValueError('Select one to three sources that actually motivate this question')
            selected = {}
            for entry in notes:
                if not isinstance(entry, dict) or set(entry) != {'key', 'note'}:
                    raise ValueError('Each selected frame source needs a key and a note')
                key = entry['key']
                if not isinstance(key, str) or key not in labels or key in selected:
                    raise ValueError('Frame source keys must be eligible and distinct')
                selected[key] = entry['note']
            notes = selected
        else:
            # Existing stored frames used a required note for every source.
            if not isinstance(notes, dict):
                raise ValueError('Invalid frame source notes')
            exact_keys(notes, list(labels), 'Frame source notes')
        if 'text' in tension or 'citations' in tension:
            raise ValueError('Do not mix assigned frame notes with free-form citations')
        if any(not isinstance(note, str) or len(note.split()) < 15 for note in notes.values()):
            raise ValueError('Frame source notes need substantive, source-specific context')
        if not isinstance(question, str) or len(question.split()) < 25:
            raise ValueError('Frame needs a substantive unresolved question')
        if re.search(r'\bS\d+\b', question+' '.join(notes.values())):
            raise ValueError('Use source keys only as field names, never in the public frame prose')
        by_key = {source['key']: source for source in sources}
        tension['text'] = '\n\n'.join(labels[key] + ': ' + depth_label(by_key[key]) + normalize_digits(note)
                                      for key, note in notes.items())
        tension['text'] += '\n\n' + normalize_digits(question)
        tension['citations'] = [{'key': key, 'text': labels[key] + ':'} for key in notes]
        return result
    text = tension.get('text', '')
    selected = {}
    for citation in tension.get('citations', []):
        phrase, key = citation.get('text'), citation.get('key')
        if re.fullmatch(r'S\d+', str(phrase)):
            if phrase != key or key not in labels or key in selected:
                raise ValueError('Invalid explicit frame source key')
            if len(re.findall(r'\b' + re.escape(key) + r'\b', text)) != 1:
                raise ValueError('Frame source key must occur exactly once')
            selected[key] = labels[key]
            citation['text'] = labels[key]
    unknown = set(re.findall(r'\bS\d+\b', text)) - selected.keys()
    if unknown:
        raise ValueError('Unknown or uncited frame source key')
    tension['text'] = re.sub(r'\bS\d+\b', lambda m: selected[m.group()], text)
    return result
