"""Editorials stay usable without borrowing the studies they discuss."""
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from build_readings import make_note
from condense_readings import annotate
from compose_issue import evidence


class EditorialReadingTests(unittest.TestCase):
    def test_actual_editorial_survives_reading_and_synthesis_boundary(self):
        rows=json.loads((ROOT/'data/library.json').read_text())
        row=next(x for x in rows if x.get('doi')=='10.3389/feduc.2026.1997466')
        row={**row,'reading':make_note(row)}
        row=annotate(row)
        reading=row['reading']
        self.assertEqual(reading['research_type'],'editorial')
        self.assertEqual(reading['findings'],'')
        self.assertEqual(reading['sample'],'')
        self.assertFalse(reading['reported_findings'])
        self.assertEqual(reading['digest']['finding'],'')
        argument=reading['digest']['longform']
        self.assertIn('Danny Glick',argument['thesis'])
        self.assertIn('planning',argument['reasoning'])
        self.assertIn('Hong Kong',argument['examples'])
        for field in ('thesis','reasoning','examples'):
            self.assertNotIn(argument[field],row['abstract_text'])
        packet=evidence([row])
        self.assertEqual(len(packet),1)
        self.assertEqual(packet[0]['level'],'abstract')
        self.assertEqual(packet[0]['research_type'],'editorial')

    def test_uncurated_editorial_does_not_relabel_passages_as_a_summary(self):
        abstract='A contributor discusses how to give feedback when learners use AI.'
        row={'kind':'scholarly','title':'Editorial: Feedback and learning',
             'doi':'10.1234/feedback','abstract_text':abstract,
             'reading':{'level':'abstract','research_type':'editorial','interpretation':abstract}}
        result=annotate(row)
        self.assertEqual(result['abstract_text'],abstract)
        digest=result['reading']['digest']
        self.assertEqual(digest['status'],'journal_abstract_preview')
        self.assertFalse(digest['interpretation'] or digest['finding'] or digest['explain'])

    def test_title_without_source_material_stays_ineligible(self):
        row={'kind':'scholarly','title':'Editorial: AI learning','doi':'10.1234/editorial'}
        row['reading']=make_note(row)
        self.assertEqual(row['reading']['level'],'citation_only')
        self.assertEqual(evidence([row]),[])

    def test_ordinary_study_keeps_actual_results(self):
        row={'kind':'scholarly','title':'An experiment with learning tools',
             'abstract_text':'We recruited 100 students for a randomized experiment. Results showed that retrieval practice improved test accuracy in the sample.'}
        reading=make_note(row)
        self.assertIn('improved test accuracy',reading['findings'])
        self.assertNotEqual(reading['research_type'],'editorial')


    def test_manual_source_checked_intake_requires_exact_metadata(self):
        from editorial_source_reviews import merge_source_checked_records, apply
        review = {
            "url":"https://example.org/checked","source_url":"https://example.org/checked",
            "source_checked":"2026-12-11","title":"How AI changes student attention",
            "author":"A. Reporter","thesis":"A source-specific thesis long enough for a public reading.",
            "reasoning":"The author connects the system design to what students do.",
            "examples":"A teacher compares an unaided task with an AI-assisted task.",
            "tension":"The example identifies a concern but does not establish prevalence.",
            "implications":"Keep the comparison visible.","open_question":"Does it transfer?",
            "qualification":"This report contains no controlled outcome test.",
            "reading_basis":"Complete original article checked.",
            "intake":{"published":"2026-12-10","venue":"Example News",
                      "lane":"AI & cognition","format":"Technology journalism",
                      "source_type":"journalism"},
        }
        rows=[]
        self.assertEqual(merge_source_checked_records(
            rows,{"entries":[review]},today=__import__("datetime").date(2026,12,14)),1)
        self.assertEqual(rows[0]["publication_date_provenance"]["basis"],
                         "editor_verified_original_publication_date")
        self.assertTrue(rows[0]["publication_date_provenance"]["independently_verified"])
        applied=apply(rows,{"entries":[review]})[0]
        self.assertEqual(applied["reading"]["level"],"curated")
        self.assertEqual(applied["reading"]["overview"],review["thesis"])
        self.assertIn("note_sha256",applied["source_review"])

    def test_audit_style_review_without_intake_does_not_create_record(self):
        from editorial_source_reviews import merge_source_checked_records
        review={"url":"https://example.org/lead","source_checked":"2026-12-11"}
        rows=[]
        self.assertEqual(merge_source_checked_records(
            rows,{"entries":[review]},today=__import__("datetime").date(2026,12,14)),0)
        self.assertEqual(rows,[])


if __name__=='__main__':unittest.main()
