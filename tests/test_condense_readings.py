"""Readable research digest regression checks. No fabricated findings or figures."""
import pathlib,sys,unittest,json
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/"scripts"))
from condense_readings import clean,condensed,annotate,concept_tags,reported_result,readable_excerpt,CURATED
class CondensedReadingTests(unittest.TestCase):
 def test_section_numbers_and_reference_artifacts_removed(self):
  s="4. Results 4.1. Common method bias and discriminant validity of the measurement structure To evaluate the discriminant validity of the four study constructs, nested confirmatory factor analyses were conducted ( Table 3 )."
  result=clean(s)
  self.assertNotIn("4. Results",result)
  self.assertNotIn("( Table 3 )",result)
 def test_finding_not_model_fit_artifact(self):
  s=("4. Results 4.1. Measurement model The four-factor measurement model fit the data well: CFI = 0.97, RMSEA = 0.04. "
     "The authors found that more frequent AI use was associated with higher perceived offloading among the respondents.")
  result=condensed(s,"finding")
  self.assertTrue("offloading" in result or not result)
  self.assertNotIn("CFI",result)
 def test_do_not_invent_empirical_findings(self):
  paper={"kind":"scholarly","doi":"10.1234/idea","title":"A conceptual examination of AI and attention",
   "reading":{"level":"abstract","overview":"This article proposes a framework of three ideas.","methods":"","findings":"","interpretation":"","limitations":""}}
  digest=annotate(paper)["reading"]["digest"]
  self.assertEqual(digest["finding"],"")
  self.assertEqual(digest["status"],"automatically_condensed_source_text")
 def test_curated_note_keeps_source_grounded_claim(self):
  paper={"kind":"scholarly","doi":"10.3389/feduc.2026.1861548","title":"The illusion of cognitive independence",
   "reading":{"level":"full_text","methods":"Online survey using Prolific.","findings":"Three learner profiles emerged.","limitations":"Cross-sectional design."}}
  digest=annotate(paper)["reading"]["digest"]
  self.assertIn("Three patterns emerged",digest["finding"])
  self.assertIn("cannot establish cause and effect",digest["limitation"])
  self.assertEqual(digest["status"],"editorially_written_from_indexed_sections")
 def test_tags_are_source_named_not_unverified_causal_paths(self):
  paper={"kind":"scholarly","title":"GenAI literacy, cognitive offloading and critical thinking",
    "reading":{"overview":"A survey of student learning.","findings":""}}
  tags=concept_tags(paper)
  self.assertIn("AI literacy",tags)
  self.assertIn("Critical thinking",tags)
  self.assertLessEqual(len(tags),3)
 def test_methodological_diagnostics_are_not_presented_as_results(self):
  diagnostic=("4. Results 4.1. Common method bias. Harman's single-factor test "
              "indicated that the first factor explained 35 percent of variance. "
              "The measurement model showed adequate fit with CFI = 0.95. "
              "Cronbach alpha suggested that all scales had acceptable reliability.")
  self.assertEqual(reported_result(diagnostic,"AI literacy and critical thinking"),"")
 def test_real_result_beats_preceding_measurement_checks(self):
  content=("Harman's single-factor test was conducted to test common method bias. "
           "Cronbach alpha values indicated adequate reliability. "
           "Specifically, AI literacy was positively correlated with critical thinking "
           "and AI-assisted problem-solving among surveyed students.")
  claim=reported_result(content,"AI literacy and critical thinking")
  self.assertIn("positively correlated",claim)
  self.assertNotIn("Cronbach",claim)
 def test_indexed_papers_have_source_labelled_results_or_explicit_omission(self):
  records=json.loads((ROOT/"data/library.json").read_text())
  records={r.get("doi"):r for r in records}
  # Psychometric diagnostics occur first in the full-text extract.
  literacy=annotate(records["10.58304/ijts.260930"])["reading"]["digest"]
  self.assertNotIn("Harman",literacy["finding"])
  self.assertNotIn("single-factor",literacy["finding"])
  self.assertIn("AI",literacy["finding"])
  self.assertEqual(literacy["finding_source"],"editorial")
  self.assertIn("450",literacy["approach"])
  self.assertIn("20",literacy["approach"])
  # The full-text extract covers instrument reliability; the source abstract
  # explicitly reports the appraisal paths.
  workers=annotate(records["10.3389/fpsyg.2026.1960382"])["reading"]["digest"]
  self.assertEqual(workers["finding_source"],"editorial")
  self.assertIn("algorithmic management",workers["idea"].lower())
  self.assertIn("challenge appraisal",workers["finding"].lower())
  self.assertNotIn("Cronbach",workers["finding"])
  adjacent=annotate(records["10.3389/fpsyg.2026.1930030"])["reading"]["digest"]
  self.assertEqual(adjacent["finding_source"],"editorial")
  self.assertIn("cross-sectional",adjacent["limitation"].lower())
  self.assertIn("did not examine generative AI",adjacent["explain"])
  # Deeper full-text extraction can reveal a substantive reported result
  # after earlier measurement checks. Do not freeze a prior missing finding.
  deeper=annotate(records["10.3389/fpsyg.2026.1939286"])["reading"]["digest"]
  self.assertNotIn("Cronbach",deeper["finding"])
  self.assertNotIn("factor loading",deeper["finding"].lower())
  self.assertIn(deeper["finding_source"],("full_text","abstract","none"))
  if deeper["finding"]:
   self.assertIn("critical thinking",deeper["finding"].lower())
 def test_editorial_summaries_are_short_and_idea_first(self):
  for doi,note in CURATED.items():
   for field,limit in [("idea",170),("explain",190),("approach",205),("finding",215),("interpretation",190),("limitation",190)]:
    line=note.get(field,"")
    self.assertLessEqual(len(line),limit,(doi,field,line))
    self.assertNotRegex(line,r"(?i)^\s*(?:the authors|the researchers|this study|we found)\b")
    self.assertNotIn("…",line,(doi,field))
  self.assertGreaterEqual(len(CURATED),26)
 def test_editorially_read_abstracts_have_correct_provenance(self):
  paper={"kind":"scholarly","doi":"10.1007/s44217-026-02332-w","title":"AI and confidence",
         "reading":{"level":"abstract","overview":"The research involved interviews with 15 postgraduate students."}}
  note=annotate(paper)["reading"]["digest"]
  self.assertEqual(note["status"],"editorially_written_from_indexed_sections")
  self.assertEqual(note["editorial_basis"],"abstract")
  self.assertIn("Heavy AI reliance",note["idea"])
  self.assertIn("15",note["approach"])
 def test_non_editorial_source_is_not_turned_into_fiction(self):
  paper={"kind":"scholarly","title":"How models explain attention switching",
         "reading":{"level":"abstract","overview":"This study explores a proposed attention model.",
                    "findings":"","methods":"","limitations":""}}
  digest=annotate(paper)["reading"]["digest"]
  self.assertEqual(digest["finding"],"")
  self.assertEqual(digest["finding_source"],"none")
  self.assertEqual(digest["idea"],paper["title"])
  self.assertEqual(digest["interpretation"],"")
 def test_source_snippets_do_not_publish_half_sentences(self):
  from condense_readings import source_snippet
  method="The participants completed a wide-ranging, extremely complicated assessment involving artificial intelligence, digital systems and many kinds of workplace behavior in several different conditions in a longitudinal design spanning many years and several organizations."
  self.assertEqual(source_snippet(method,"approach",90),"")
 def test_automatic_excerpt_removes_author_centred_lead_without_inventing_a_result(self):
  result=readable_excerpt("The authors found that AI usage was positively associated with reported task-switching.",limit=150)
  self.assertEqual(result,"AI usage was positively associated with reported task-switching.")
  interpret=readable_excerpt("The authors suggest that AI may help workers manage interruptions.",role="interpretation")
  self.assertIn("The authors suggest that",interpret)
  self.assertIn("may help",interpret)
 def test_automatic_digest_preserves_uncertain_language(self):
  paper={"kind":"scholarly","doi":"10.0000/example","title":"Attention and AI",
         "abstract_text":"Data suggested that AI use was associated with higher self-reported attention. This survey involved 100 students.",
         "reading":{"level":"abstract","overview":"The authors found that reported attention was associated with AI use.",
                    "findings":"The authors found that AI use was positively associated with self-reported attention.",
                    "methods":"The authors surveyed 100 students.",
                    "limitations":"These results cannot establish causal effects.","interpretation":""}}
  digest=annotate(paper)["reading"]["digest"]
  self.assertIn("associated",digest["finding"])
  self.assertNotRegex(digest["finding"],r"(?i)^the authors")
 def test_public_commentary_uses_purposeful_plain_language(self):
  from condense_readings import PUBLIC_COMMENTARY
  self.assertEqual(len(PUBLIC_COMMENTARY),16)
  record={"kind":"nonacademic","title":"What is the Socratic method? Could it be used to test students in an age of AI?",
          "url":"https://theconversation.com/what-is-the-socratic-method-could-it-be-used-to-test-students-in-an-age-of-ai-287498",
          "reading":{"level":"curated","overview":"Plato’s dialogues show that learning takes place through reflective thought."}}
  digest=annotate(record)["reading"]["digest"]
  self.assertIn("Questioning assumptions",digest["idea"])
  self.assertNotIn("Plato",digest["idea"])
  self.assertNotIn("The source describes",digest["idea"])
  self.assertEqual(digest["finding"],"")
 def test_attribution_clauses_are_not_written_in_new_commentary_summaries(self):
  from condense_readings import PUBLIC_COMMENTARY
  for idea in PUBLIC_COMMENTARY.values():
   self.assertNotRegex(idea,r"(?i)^(?:the authors|the source|one interpretation is that|the paper)")
class HeadlinePolicyTests(unittest.TestCase):
 def test_raw_statistics_are_never_promoted_to_a_headline(self):
  result=("In contrast, cognitive load was negatively correlated with AI Literacy "
          "(r = −0.361, p < 0.01), self-reported Complex Problem-Solving Skills "
          "(r = −0.368, p < 0.01), and Systematic Thinking Skills (r = −0.271, p < 0.01).")
  paper={"kind":"scholarly","title":"AI literacy and cognitive load",
         "abstract_text":result,"reading":{"level":"abstract","findings":result}}
  published=annotate(paper)
  digest=published["reading"]["digest"]
  self.assertEqual(digest["idea"],paper["title"])
  self.assertIn("negatively correlated",digest["finding"])
  self.assertIn("p < 0.01",digest["finding"])
  self.assertEqual(published["reading"]["findings"],result)
  self.assertEqual(published["abstract_text"],result)

 def test_even_short_clean_findings_need_editorial_work(self):
  result="Results showed that AI use was associated with higher self-reported attention."
  paper={"kind":"scholarly","title":"Reported attention and AI use",
         "reading":{"level":"abstract","findings":result}}
  digest=annotate(paper)["reading"]["digest"]
  self.assertEqual(digest["idea"],paper["title"])
  self.assertIn("associated",digest["finding"])

 def test_source_title_keeps_long_subtitle_and_qualification(self):
  title=("AI assistance and learning: "+"Evidence from a specific educational setting "*6+
         "without evidence of independent learning gains")
  paper={"kind":"scholarly","title":title,"reading":{"level":"abstract"}}
  self.assertEqual(annotate(paper)["reading"]["digest"]["idea"],title)

 def test_machine_thesis_is_not_split_into_a_benefit_only_headline(self):
  thesis="AI makes assignments easier. However, independent learning may suffer."
  from test_prepared_reading_schema import generated
  paper=generated(kind="nonacademic",claim_field="thesis",claim_text=thesis,
                  support={"examples":"A teacher compares what students submitted with what they explained independently."})
  paper.update(title="The tradeoffs of AI in education",reading={"level":"curated"})
  digest=annotate(paper)["reading"]["digest"]
  self.assertEqual(digest["idea"],paper["title"])
  self.assertEqual(digest["explain"],thesis)

 def test_rebuilding_replaces_a_stale_extracted_headline(self):
  result="Results showed that AI use was associated with higher self-reported attention."
  paper={"kind":"scholarly","title":"Reported attention and AI use",
         "reading":{"level":"abstract","findings":result,"digest":{"idea":result}}}
  once=annotate(paper)
  self.assertEqual(once["reading"]["digest"]["idea"],paper["title"])
  self.assertEqual(annotate(once),once)

class ReadingCompletenessTests(unittest.TestCase):
 def test_long_intact_result_is_not_discarded_to_fit_a_card(self):
  result="The results showed that AI assistance was associated with stronger self-reported monitoring during the writing task, although the association was not observed for independent performance after the tool was removed."
  paper={"kind":"scholarly","title":"AI and monitoring", "abstract_text":result,
   "reading":{"level":"abstract","findings":result}}
  digest=annotate(paper)["reading"]["digest"]
  self.assertEqual(digest["finding"],readable_excerpt(result,limit=600))
  self.assertIn("although",digest["finding"])
  self.assertNotIn("…",digest["finding"])
 def test_methods_try_a_later_intact_sentence(self):
  from condense_readings import source_snippet
  background="This extremely detailed background about methods and research paradigms is not a usable procedural account "*8+". "
  method="Two naturally occurring course sections (n = 47) were compared using multiple regression and inductive content analysis."
  self.assertEqual(source_snippet(background+method,"approach"),method)
 def test_research_aim_and_anaphoric_result_are_not_findings(self):
  for statement in [
   "This exploratory study examined whether structured AI scaffolding is associated with different outcomes in computational thinking and metacognitive regulation.",
   "To examine cognitive consequences, this study employed a field design to investigate how feedback was associated with cognitive load during a business simulation.",
   "While confidence was descriptively lower in one group, we find the same pattern in the comparison group."]:
   self.assertEqual(reported_result(statement,maxlen=600),"")
 def test_generic_background_is_not_a_method(self):
  from condense_readings import source_snippet
  self.assertEqual(source_snippet("AI has become increasingly important for how people learn and work in a changing society.","approach"),"")
 def test_research_leads_distinguish_paraphrases_from_abstract_excerpts(self):
  from condense_readings import ABSTRACT_LEADS
  rows=json.loads((ROOT/"data/public-library.json").read_text())
  indexed={x.get("doi") or x["url"]:x for x in rows}
  for key in ABSTRACT_LEADS.keys() & indexed.keys():
   lead=ABSTRACT_LEADS[key]
   row=indexed[key]
   digest=annotate(row)["reading"]["digest"]
   if row.get("verified_article_review") and (row.get("editorial_digest") or {}).get("explain"):
    checked_explanation=row["editorial_digest"]["explain"]
    self.assertEqual(digest["explain"],checked_explanation)
    self.assertNotIn(checked_explanation,row["abstract_text"])
    self.assertEqual(digest["editorial_basis"],"publisher_full_article_paraphrased")
    continue
   if digest.get("finding"):
    continue  # A later reading may identify a result.
   self.assertEqual(digest["explain"],lead)
   self.assertNotIn(lead,row["abstract_text"])
   self.assertEqual(digest["explain_source"],"abstract_paraphrase")
  abstract="In this study we examine how workers use chatbots to plan their tasks."
  future={"kind":"scholarly","title":"Chatbots at work","abstract_text":abstract,
          "reading":{"level":"abstract"}}
  digest=annotate(future)["reading"]["digest"]
  self.assertEqual(digest["explain"],abstract)
  self.assertEqual(digest["explain_source"],"abstract_excerpt")
 def test_missing_limitations_stay_missing(self):
  paper={"kind":"scholarly","title":"An AI study","abstract_text":"The authors surveyed 47 students about their learning activities.","reading":{"level":"abstract","limitations":""}}
  self.assertEqual(annotate(paper)["reading"]["digest"]["limitation"],"")
 def test_compound_mediated_is_not_an_effect_predicate(self):
  statement="The evidence base was characterized by strong representation from several countries, suggesting that concerns surrounding AI-mediated knowledge validation had emerged as a global educational phenomenon."
  self.assertEqual(reported_result(statement,maxlen=600),"")
 def test_method_prefers_design_and_sample_over_privacy_boilerplate(self):
  from condense_readings import source_snippet
  privacy="Data were collected anonymously and kept strictly confidential."
  design="This study employed a cross-sectional survey of 807 teachers recruited through convenience and snowball sampling."
  self.assertEqual(source_snippet(privacy+" "+design,"approach"),design)
 def test_limitation_is_not_a_claim_about_ai_capability(self):
  from condense_readings import source_snippet
  conclusion="The analysis suggests that AI cannot replace the reflective judgment that teachers bring to their own practice."
  limitation="The cross-sectional design cannot establish the direction of the relationships."
  self.assertEqual(source_snippet(conclusion+" "+limitation,"limitations"),limitation)
 def test_abstract_fallback_method_keeps_its_own_provenance(self):
  paper={"kind":"scholarly","title":"AI and attention", "abstract_text":"We conducted interviews with 47 students about their learning habits.",
   "analysis":{"fulltext_url":"https://example.org/paper","methods":"The section extraction is incomplete."},
   "reading":{"level":"full_text","methods":"The section extraction is incomplete."}}
  digest=annotate(paper)["reading"]["digest"]
  self.assertEqual(digest["approach_source"],"abstract")
  self.assertIn("47 students",digest["approach"])
 def test_truncated_source_sentences_do_not_pass_as_intact_findings(self):
  for fragment in [
   "Experiment 1 showed that higher AI assistance significantly increased metacognitive disengageme",
   "The results showed that AI use predicted a higher score, and the"]:
   self.assertEqual(reported_result(fragment,maxlen=600),"")

class EvidenceRoleTests(unittest.TestCase):
 def test_concrete_result_after_figure_reference_keeps_hedge(self):
  from condense_readings import reported_result_bundle, source_sentences
  method="We collected gender and education level for each participant (Fig. S1)."
  result="Results suggest that the students made more revisions after the workshop."
  self.assertEqual(list(source_sentences(method+" "+result)), [method, result])
  self.assertEqual(reported_result_bundle(method+" "+result), result)
  self.assertEqual(reported_result_bundle("The analysis showed that the condition differed (Fig."), "")

 def test_source_counts_and_qualitative_accounts_survive_without_significance(self):
  from condense_readings import reported_result_bundle
  for observed in ("91 of 224 sessions submitted an answer to the final case.",
                   "Interviewees described how checking each suggestion interrupted their drafting.",
                   "There was no difference in recall between conditions."):
   self.assertEqual(reported_result_bundle(observed), observed)

 def test_result_from_abstract_keeps_its_basis_with_full_text_methods(self):
  from condense_readings import annotate
  paper={"kind":"scholarly","title":"Recall after revision",
         "abstract_text":"There was no difference in recall between conditions.",
         "analysis":{"methods":"Students completed the same task twice."},
         "reading":{"level":"full_text","findings":"A leftover draft predicted lasting improvements in all outcomes."}}
  d=annotate(paper)["reading"]["digest"]
  self.assertEqual(d["finding"], paper["abstract_text"])
  self.assertEqual(d["finding_source"], "abstract")

 def test_duplicate_roles_and_source_excerpts_stay_in_the_right_queue(self):
  from reading_depth import depth_audit, distinct_summary_roles
  self.assertFalse(distinct_summary_roles(["The same sentence.", "THE SAME SENTENCE"]))
  self.assertTrue(distinct_summary_roles(["The drawing task.", "", "Students erased more lines."]))
  row={"kind":"scholarly","doi":"10.9999/archive","reading":{"level":"abstract","digest":{
       "status":"automatically_condensed_source_text","finding_source":"none"}}}
  report=depth_audit([row])
  self.assertEqual(report["summary_review"][0]["id"],row["doi"])
  self.assertIn("no_result_or_source_context",report["summary_review"][0]["reasons"])
  row["verified_article_review"]={"methods":"Checked against published source."}
  self.assertFalse(depth_audit([row])["summary_review"])

if __name__=="__main__":unittest.main()
