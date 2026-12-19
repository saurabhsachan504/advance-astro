import asyncio
from datetime import datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from fastapi import HTTPException

import app.astro_chat as astro_chat
from app.astro_chat import SYSTEM_PROMPT, _answer_shape, _apply_family_timing_sequence, _best_muhurat_window, _binary_life_reply, _business_partner_loyalty_reply, _clean_chat_markdown, _completion_max_tokens, _contains_devanagari, _context_budget, _english_fallback, _estimate_prompt_tokens, _filter_references_for_question, _first_paragraph_verified_facts, _fit_messages_to_context, _format_consultation_reply, _functional_planet_reply, _is_business_partner_loyalty_question, _is_functional_planet_question, _is_partner_loyalty_question, _knowledge_context, _llm_failure_fallback, _model_chart_facts, _muhurat_dates_from_message, _muhurat_event_from_text, _muhurat_finder_guidance, _muhurat_followup_reply, _natural_topic_reply, _profile_life_context, _question_intent, _rank_timing_windows_with_transits, _reading_domain, _reference_category, _reference_section_label, _relationship_loyalty_reply, _requested_analysis_layers, _response_language, _retrieval_query, _specialist_hindi_reply, _timing_addendum, _timing_windows, _transit_support_for_candidate, _with_timing_addendum, answer_astro_question
from app.config import Settings
from app.schemas import AstroChatRequest


def test_roman_hinglish_retrieval_query_has_canonical_topics():
    question = "mera current gochar kundli aur dasha ke sath kaise dekhen?"
    expanded = _retrieval_query(question)

    assert question in expanded
    assert "gochar transit current planetary movement" in expanded
    assert "birth chart lagna houses" in expanded
    assert "vimshottari dasha mahadasha antardasha" in expanded


def test_devanagari_question_is_expanded_with_matching_topics():
    expanded = _retrieval_query("मेरे करियर और वर्तमान दशा को कैसे समझना चाहिए?")

    assert "career work job business" in expanded
    assert "vimshottari dasha mahadasha antardasha" in expanded


def test_english_retrieval_query_is_not_rewritten():
    question = "How should I understand my current transits and dasha?"
    assert _retrieval_query(question) == question


def test_question_normaliser_preserves_raw_text_but_repairs_safe_hinglish_typos_for_routing():
    raw_question = "Meri marrige love ya arranged hogi aur jeewansathi kha milga?"
    normalised = astro_chat._normalise_question_for_understanding(raw_question)

    assert raw_question == "Meri marrige love ya arranged hogi aur jeewansathi kha milga?"
    assert normalised == "Meri marriage love ya arranged hogi aur jeevansathi kahan milega?"
    assert astro_chat._response_language(raw_question).startswith("Hindi")
    assert astro_chat._question_keyword_matches(raw_question, "marriage")
    assert astro_chat._relationship_question_kind(normalised) == "marriage_type"
    assert astro_chat._question_semantic_plan(normalised)["primary_domain"] == "relationships"
    meeting_question = astro_chat._normalise_question_for_understanding("mera jeewansathi kha milga")
    assert meeting_question == "mera jeevansathi kahan milega"
    assert astro_chat._is_relationship_subject_question(meeting_question)
    assert astro_chat._relationship_question_kind(meeting_question) == "meeting_context"
    saturn_question = astro_chat._normalise_question_for_understanding("meri sade saati kab khatm hogi")
    assert saturn_question == "meri sade sati kab khatm hogi"
    assert astro_chat._asks_saturn_cycle(saturn_question)
    assert astro_chat._needs_transit(saturn_question)
    assert astro_chat._normalise_question_for_understanding("Kanpur, 16-12-2026") == "Kanpur, 16-12-2026"


def test_typo_normaliser_preserves_foreign_study_to_job_sequence_for_direct_reply():
    raw_question = "Should I chnge my job after foriegn study?"
    question = astro_chat._normalise_question_for_understanding(raw_question)
    plan = astro_chat._question_semantic_plan(question)
    answer = astro_chat._compositional_life_reply(question, {"semantic_plan": plan}, "English")

    assert question == "Should I change my job after foreign study?"
    assert "foreign_study_to_job" in plan["components"]
    assert astro_chat._is_foreign_study_to_job_sequence(question)
    assert answer is not None and answer.startswith("Complete the foreign-study phase")


def test_marriage_relocation_and_savings_question_is_not_misrouted_as_study_focus():
    question = (
        "Shaadi ke baad agar partner ki job ke liye baar-baar city change karni pade, "
        "to kya relationship mein stability rahegi? Aur pehle savings/ghar par focus "
        "karna better hoga ya family planning par?"
    )

    assert astro_chat._is_personal_marriage_context(question)
    assert not astro_chat._is_education_first_question(question)
    assert astro_chat._reading_domain(question, ()) == "relationships"
    assert astro_chat._education_subject_reply(question, "Hindi (Devanagari only)") is None
    assert astro_chat._grounded_core_domain(question) == "marriage"


def test_marriage_specialist_router_covers_private_partner_and_family_questions():
    cases = {
        "You meri wife ka koi ex-boyfriend to nhi hoga? uska nature kaisa hoga?": "partner_private_history",
        "Shaadi se kitne mahine pehle meri apne partner se mulaqat hogi?": "meeting_lead_time",
        "Kya mera partner padhai mein mujhse zyada qualified hoga?": "partner_qualification",
        "Jhagda hone par pehle kaun manayega—main ya mera partner?": "conflict_initiator",
        "Mere partner ka parivar chhota hoga ya bada?": "partner_family_size",
        "Kya mera partner dharmik soch ka hoga ya modern lifestyle wala?": "partner_lifestyle",
        "Kya shaadi ke turant baad abroad travel ya honeymoon ka yog hai?": "post_marriage_travel",
        "2027 mein shaadi karna zyada lucky rahega ya 2028 mein?": "marriage_year_comparison",
        "Kya mera partner apni health aur fitness ko lekar serious hoga?": "partner_health_boundary",
        "Kya shaadi ke waqt ya baad mein sasural se financial madad ya gift milega?": "inlaw_finance",
        "Kya meri shaadi mein kisi relative ya mediator ki wajah se rishta judega?": "meeting_mediator",
        "Kya shaadi ke baad mere doston se milna-julna aur social life kam ho jayegi?": "post_marriage_social_life",
        "Kya mera partner zyada funny aur jolly hoga ya shaant aur introvert?": "partner_traits",
        "Kya meri kundli mein Bhakoot ya Gana dosh ki koi dikkat hai?": "matching_requirements",
    }

    for question, expected_kind in cases.items():
        assert astro_chat._marriage_specialist_question_kind(question) == expected_kind
        reply = astro_chat._marriage_specialist_category_reply(question, "Hindi (Hinglish)")
        assert reply is not None and len(reply) > 100
    assert astro_chat._is_personal_marriage_context(
        "You meri wife ka koi ex-boyfriend to nhi hoga?"
    )


def test_marriage_specialist_router_keeps_private_boundaries_and_matching_requirements_visible():
    private_reply = astro_chat._marriage_specialist_category_reply(
        "You meri wife ka koi ex-boyfriend to nhi hoga? uska nature kaisa hoga?",
        "English",
    )
    matching_reply = astro_chat._marriage_specialist_category_reply(
        "Kya meri kundli mein Bhakoot ya Gana dosh ki koi dikkat hai?",
        "English",
    )

    assert private_reply is not None and "private relationship history" in private_reply
    assert matching_reply is not None and "Both people’s birth date" in matching_reply


def test_probability_timing_phrases_reach_the_calculated_timing_layer():
    assert _question_intent("Shaadi se kitne mahine pehle meri partner se mulaqat hogi?") == "timing"
    assert _question_intent("In how many months could I change jobs?") == "timing"
    assert _question_intent("How many weeks before admission should I apply?") == "timing"


def test_meeting_before_marriage_uses_a_labelled_probability_band_not_a_fixed_date():
    specialist = astro_chat._marriage_specialist_category_reply(
        "Shaadi se kitne mahine pehle meri apne partner se mulaqat hogi?",
        "Hindi (Hinglish)",
    )
    hindi = _timing_addendum(
        {
            "domain": "relationships and marriage",
            "question_focus": "meeting_lead_time",
            "candidate_windows": [
                {"start": "2027-10-01T00:00:00+05:30", "end": "2028-03-31T00:00:00+05:30"},
            ],
        },
        "Hindi (Hinglish)",
    )
    english = _timing_addendum(
        {
            "domain": "relationships and marriage",
            "question_focus": "meeting_lead_time",
            "candidate_windows": [
                {"start": "2027-10-01T00:00:00+05:30", "end": "2028-03-31T00:00:00+05:30"},
            ],
        },
        "English",
    )

    assert specialist is not None and "लगभग 6–12" in specialist
    assert "गणना में" in hindi
    assert "6–12" not in hindi
    assert "October 2027 to March 2028" in english
    assert "period leading into it" in english

    rendered = _with_timing_addendum(
        "लगभग 6–12 महीने पहले मुलाकात या गंभीर बात शुरू होने की संभावना दिखाई देती है।",
        hindi,
        "Shaadi se kitne mahine pehle meri apne partner se mulaqat hogi?",
    )
    assert rendered.startswith("लगभग 6–12 महीने")
    assert rendered.count("6–12") == 1


def test_core_marriage_validator_requires_direct_relocation_and_priority_conclusions():
    question = (
        "Shaadi ke baad agar partner ki job ke liye baar-baar city change karni pade, "
        "to kya relationship mein stability rahegi? Aur pehle savings/ghar par focus "
        "karna better hoga ya family planning par?"
    )
    generic_answer = (
        "आपके चार्ट में मंगल का प्रभाव चतुर्थ भाव से जुड़ा है। करियर और परिवार के बीच "
        "प्राथमिकता तय करने के लिए जीवनसाथी के करियर और वित्तीय लक्ष्यों में संतुलन बनाना आवश्यक है। "
        "संपत्ति के किसी बड़े निर्णय के लिए कानूनी दस्तावेजों की जांच करें।"
    )

    issues = astro_chat._core_missing_clause_issues(question, generic_answer)

    assert "missing_clause:relocation" in issues
    assert "missing_clause:relationship_stability" in issues
    assert "missing_clause:home_savings_family_priority" in issues


def test_post_marriage_relocation_priority_keeps_a_complete_fallback_not_finance_only():
    question = (
        "Shaadi ke baad agar partner ki job ke liye baar-baar city change karni pade, "
        "to kya relationship mein stability rahegi? Aur pehle savings/ghar par focus "
        "karna better hoga ya family planning par?"
    )
    reading_lens = {
        "semantic_plan": {
            "primary_domain": "relationships",
            "components": [],
            "requires_compositional_reply": True,
        },
        "relevant_houses_and_lords": [
            {"house_from_lagna": 7, "lord": "Saturn", "lord_sign": "Taurus", "lord_house_from_lagna": 10},
            {"house_from_lagna": 4, "lord": "Mars", "lord_sign": "Virgo", "lord_house_from_lagna": 2},
        ],
        "active_timing": {"lord": "Mercury", "antardasha_lord": "Jupiter"},
    }

    assert astro_chat._is_post_marriage_relocation_priority_question(question)
    assert "post_marriage_finance" not in astro_chat._question_intent_components(question)
    answer = astro_chat._contract_safe_life_reply(question, reading_lens, "Hindi (Devanagari only)")

    assert answer is not None
    assert "शहर" in answer and "बचत" in answer and "परिवार-नियोजन" in answer
    assert "सप्तम भाव" in answer and "चतुर्थ भाव" in answer


def test_core_writer_brief_preserves_original_question_and_only_scoped_fact_candidates():
    raw_question = "Meri marrige ke baad partner ki job ke saath city change ho to relation stable rahega?"
    normalised_question = astro_chat._normalise_question_for_understanding(raw_question)
    context = {
        "question": raw_question,
        "normalised_question_for_understanding": normalised_question,
        "response_language": "Hindi (Devanagari only)",
        "grounded_answer_contract": {
            "explicit_subquestions": ["Address relocation and relationship stability."],
        },
        "calculated_chart_facts": {
            "question_scoped_domain_evidence": [
                {
                    "domain": "relationships",
                    "relevant_houses_and_lords": [
                        {"house_from_lagna": 7, "lord": "Saturn", "lord_sign": "Taurus", "lord_house_from_lagna": 10},
                    ],
                    "natural_significators": [],
                },
            ],
            "active_timing": {"lord": "Mercury", "antardasha_lord": "Jupiter"},
        },
    }

    brief = astro_chat._core_consultation_writer_brief(context)

    assert brief["original_question"] == raw_question
    assert brief["normalised_question"] == normalised_question
    assert brief["answer_clauses_in_order"] == ["Address relocation and relationship stability."]
    assert any("Saturn is the relationships house-7 lord" in fact for fact in brief["verified_fact_candidates"])
    assert any("Mercury Mahadasha and Jupiter Antardasha" in fact for fact in brief["verified_fact_candidates"])


def test_core_writer_brief_adds_fact_free_relevant_golden_examples():
    question = (
        "Shaadi ke baad partner ki job ke liye city change ho to relationship stable rahega, "
        "aur savings ya family planning mein kya pehle rakhein?"
    )
    brief = astro_chat._core_consultation_writer_brief({
        "question": question,
        "response_language": "Hindi (Devanagari only)",
        "grounded_answer_contract": {},
        "calculated_chart_facts": {},
    })

    examples = brief["golden_response_examples"]

    assert len(examples) == 2
    assert any(item["topic"] == "relocation, home, and family priority" for item in examples)
    assert all("Saturn" not in item["answer_pattern"] for item in examples)


def test_stricter_core_validator_requires_decision_and_specialist_clauses():
    business_question = "Should I start a solo business with a friend as partner, and what financial risk should I watch?"
    business_issues = astro_chat._core_missing_clause_issues(
        business_question,
        "Mercury in the tenth house supports business planning.",
    )
    education_question = "Should I choose a research master's or a job-oriented professional course?"
    education_issues = astro_chat._core_missing_clause_issues(
        education_question,
        "Jupiter in the ninth house supports education.",
    )

    assert "missing_clause:direct_comparison_conclusion" in business_issues
    assert "missing_clause:friend_partnership_context" in business_issues
    assert "missing_clause:research_track" in education_issues
    assert "missing_clause:job_oriented_track" in education_issues


def test_intent_planner_receives_original_question_alongside_safe_normalisation():
    raw_question = "Meri marrige love ya arranged hogi aur jeewansathi kha milga?"
    normalised_question = astro_chat._normalise_question_for_understanding(raw_question)

    messages = astro_chat._intent_planner_messages(
        normalised_question,
        [],
        original_question=raw_question,
    )
    payload = astro_chat.json.loads(messages[-1]["content"])

    assert payload["latest_question"] == raw_question
    assert payload["normalised_question_for_reference"] == normalised_question


def test_confident_core_planner_makes_multiple_same_domain_clauses_authoritative():
    question = "Shaadi ke baad partner ki job continue hogi, aur mere career ko support milega?"
    plan = astro_chat._validated_llm_intent_plan(
        '''{
          "language":"Hinglish", "primary_domain":"relationships", "domains":["relationships"],
          "question_form":"comparison", "relation":"combined",
          "options":["partner work","career support"],
          "subquestions":["partner work orientation","support for the visitor career"],
          "timing_needed":false, "needs_dasha":true, "needs_transit":false,
          "followup_reference":"none", "safety_level":"normal", "confidence":0.91
        }''',
        question,
    )
    merged = astro_chat._merge_llm_intent_plan(
        {
            "primary_domain": "relationships",
            "supporting_domains": [],
            "all_domains": ["relationships"],
            "intent": "reading",
            "components": [],
            "relation": None,
            "requires_compositional_reply": False,
        },
        plan,
    )
    contract = astro_chat._grounded_answer_contract(question, "Hindi (Devanagari only)", merged, {})

    assert merged["core_planner_authoritative"] is True
    assert merged["requires_compositional_reply"] is True
    assert contract["planner_understanding"]["options"] == ["partner work", "career support"]
    assert contract["planner_understanding"]["authoritative_for_core"] is True


def test_core_validator_keeps_business_and_education_clauses_visible():
    business_question = "Should I choose a job or launch a solo business in a technology sector?"
    business_incomplete = astro_chat._answer_validation_issues(
        "Mercury in the tenth house supports a practical approach.",
        business_question,
        "English",
        expected_domain="career",
    )
    business_complete = astro_chat._answer_validation_issues(
        "A job can remain the stable base while an independent solo business is tested gradually in a technology sector. "
        "Mercury in the tenth house supports a practical approach.",
        business_question,
        "English",
        expected_domain="career",
    )
    education_question = "Should I choose a research degree abroad, and how should I prepare for admission?"
    education_incomplete = astro_chat._answer_validation_issues(
        "Jupiter in the ninth house supports a thoughtful path.",
        education_question,
        "English",
        expected_domain="education",
    )
    education_complete = astro_chat._answer_validation_issues(
        "A research degree abroad can be considered after matching the course and admission preparation to your long-term study goals. "
        "Jupiter in the ninth house supports a thoughtful education path.",
        education_question,
        "English",
    )

    assert "missing_clause:employment_option" in business_incomplete
    assert "missing_clause:business_structure" in business_incomplete
    assert "missing_clause:business_direction" in business_incomplete
    assert not any(issue.startswith("missing_clause:") for issue in business_complete)
    assert "missing_clause:academic_choice" in education_incomplete
    assert "missing_clause:foreign_study" in education_incomplete
    assert "missing_clause:academic_outcome_context" in education_incomplete
    assert not any(issue.startswith("missing_clause:") for issue in education_complete)


def test_core_binary_questions_require_a_warm_direct_verdict_and_probability_policy():
    education_question = "Kya meri kundli mein higher studies ke yog hain?"
    comparison_question = "Science ya Commerce mein se kaunsi stream better rahegi?"
    semantic_plan = {
        "primary_domain": "education",
        "supporting_domains": [],
        "all_domains": ["education"],
        "intent": "reading",
        "components": [],
        "relation": "single_subject",
    }

    assert astro_chat._is_core_binary_question(education_question)
    assert astro_chat._is_core_binary_question('"Kya meri kundli mein higher studies ke yog hain?"')
    assert not astro_chat._is_core_binary_question(comparison_question)
    contract = astro_chat._grounded_answer_contract(
        education_question,
        "Hindi (Devanagari only)",
        semantic_plan,
        {},
    )
    assert "हाँ, अनुकूल संभावना है" in contract["verdict_policy"]
    assert "broad possibility" in contract["probability_policy"]

    evasive = astro_chat._answer_validation_issues(
        "आपकी कुंडली में गुरु की महादशा उच्च शिक्षा के लिए सहायक संकेत देती है।",
        education_question,
        "Hindi (Devanagari only)",
    )
    direct = astro_chat._answer_validation_issues(
        "हाँ, उच्च शिक्षा के लिए अनुकूल संभावना है। गुरु की महादशा इस दिशा में सहायक संकेत देती है।",
        education_question,
        "Hindi (Devanagari only)",
    )
    assert "missing_direct_verdict" in evasive
    assert "missing_direct_verdict" not in direct


def test_core_consultations_mirror_roman_hinglish_and_use_writer_for_rich_choices():
    roman_question = "10th ke baad Science, Commerce ya Arts mein se kaunsi stream best rahegi?"
    hindi_question = "दसवीं के बाद विज्ञान, वाणिज्य या कला में से कौन सी धारा ठीक रहेगी?"
    english_question = "Should I choose a research master's or a professional certification?"
    context = {
        "calculated_chart_facts": {
            "question_scoped_domain_evidence": [{
                "relevant_houses_and_lords": [{"house_from_lagna": 5, "lord": "Mercury"}],
                "natural_significators": [{"planet": "Mercury", "house_from_lagna": 10}],
            }],
        },
    }
    settings = Settings(grounded_answer_generator_enabled=True)

    assert astro_chat._is_roman_hinglish_core_consultation(roman_question)
    assert not astro_chat._is_roman_hinglish_core_consultation(hindi_question)
    assert astro_chat._consultation_response_language(roman_question) == "Hinglish (Roman script)"
    assert astro_chat._consultation_response_language(hindi_question) == "Hindi (Devanagari only)"
    assert astro_chat._consultation_response_language(english_question) == "English"
    assert astro_chat._use_grounded_answer_generator(
        settings, roman_question, "Calculated comparison fallback.", context,
    )
    assert "Roman Hinglish" in astro_chat.CORE_GROUNDED_SYSTEM_PROMPT
    assert "reader-friendly order" in astro_chat._core_grounded_writer_instruction({
        "question": roman_question,
        "answer_blueprint": {"generation_mode": "grounded_consultation", "gemini_style_core_domain": "education"},
        "grounded_answer_contract": {"explicit_subquestions": ["Compare all stated stream options."]},
    })


def test_core_comparison_validator_accepts_a_clear_roman_hinglish_preference():
    question = "10th ke baad Science, Commerce ya Arts mein se kaunsi stream best rahegi?"
    answer = (
        "Commerce aapke liye sabse naturally suit kar sakta hai, jabki Science second option rahega "
        "aur Arts creative interest ke saath consider kiya ja sakta hai. Mercury ka relevant chart factor "
        "practical learning aur analysis ko support karta hai."
    )

    assert "missing_clause:direct_comparison_conclusion" not in astro_chat._core_missing_clause_issues(
        question, answer,
    )


def test_muhurat_question_requests_location_and_date_range_in_both_languages():
    hindi = _muhurat_finder_guidance("Griha pravesh ka shubh muhurat bataye", "Hindi (Hinglish)")
    english = _muhurat_finder_guidance("Please find an auspicious date for a vehicle purchase", "English")
    business_launch = _muhurat_finder_guidance(
        "Naya business launch karne ke liye kaunsa mahina aur din sabse shubh rahega?",
        "Hindi (Hinglish)",
    )

    assert hindi is not None and "शहर/स्थान" in hindi and "31 दिन" in hindi
    assert english is not None and "city or location" in english and "date range" in english
    assert business_launch is not None and "31" in business_launch
    assert _muhurat_finder_guidance("Meri shaadi kab hogi?", "Hindi (Hinglish)") is None


def test_muhurat_event_detection_covers_each_supported_chat_event():
    assert _muhurat_event_from_text("Shaadi ke liye shubh tareekh bataye") == "marriage"
    assert _muhurat_event_from_text("Griha pravesh ka shubh muhurat") == "griha_pravesh"
    assert _muhurat_event_from_text("Property purchase ke liye muhurat") == "property_purchase"
    assert _muhurat_event_from_text("Vehicle purchase ka shubh time") == "vehicle_purchase"
    assert _muhurat_event_from_text("Business launch ke liye muhurat") == "business_launch"
    assert _muhurat_event_from_text("Office inauguration ke liye muhurat") == "office_inauguration"
    assert _muhurat_event_from_text("Yatra ka shubh muhurat") == "travel"
    assert _muhurat_event_from_text("Naming ceremony ke liye auspicious date") == "naming_ceremony"
    assert astro_chat._MUHURAT_EVENT_LABELS_HI["business_launch"] == "व्यवसाय शुरू करने"


def test_muhurat_followup_accepts_indian_and_iso_date_ranges():
    assert _muhurat_dates_from_message("Kanpur, 16-12-2026 to 31-12-2026") == (datetime(2026, 12, 16).date(), datetime(2026, 12, 31).date())
    assert _muhurat_dates_from_message("Kanpur, 2026-12-16") == (datetime(2026, 12, 16).date(), datetime(2026, 12, 16).date())
    assert _muhurat_dates_from_message("Kanpur, 22\u201331 December 2026") == (datetime(2026, 12, 22).date(), datetime(2026, 12, 31).date())


def test_muhurat_followup_recovers_event_from_the_server_location_prompt():
    question = "Kanpur, 22-12-2026 se 31-12-2026 ke beech"
    history = [{
        "role": "assistant",
        "content": "For a business launch local Muhurat, please share the city or location and date range.",
    }]

    assert astro_chat._pending_muhurat_event(question, history) == "business_launch"


def test_muhurat_followup_keeps_business_launch_when_generic_prompt_lists_office_opening():
    question = "Lucknow, 5\u201315 January 2027"
    history = [{
        "role": "assistant",
        "content": (
            "For a business launch, commercial contract, or office-opening Muhurat, "
            "please share the city or location and date range."
        ),
    }]

    assert astro_chat._pending_muhurat_event(question, history) == "business_launch"


def test_muhurat_followup_reuses_the_latest_city_and_range_for_a_new_business_event(monkeypatch):
    captured = {}

    async def fake_search_locations(query):
        assert query == "Lucknow"
        return [{"label": "LUCKNOW, UTTAR PRADESH, INDIA", "latitude": 26.8467, "longitude": 80.9462, "timezone": "Asia/Kolkata"}]

    def fake_muhurat(plan_request):
        captured["event"] = plan_request.event
        captured["start"] = plan_request.date.isoformat()
        captured["end"] = plan_request.end_date.isoformat()
        return {
            "event_label": "Office inauguration",
            "windows": [{"start": "2027-01-15T09:36:00+05:30", "end": "2027-01-15T10:56:00+05:30", "choghadiya": "Amrit"}],
        }

    monkeypatch.setattr(astro_chat, "search_locations", fake_search_locations)
    monkeypatch.setattr(astro_chat, "muhurat", fake_muhurat)
    request = AstroChatRequest(
        birth_datetime=datetime(1995, 8, 15, 10, 30), timezone="Asia/Kolkata", latitude=28.6139, longitude=77.2090,
        question="Office inauguration ke liye bhi isi range mein muhurat batao",
        history=[
            {"role": "user", "content": "Naya business launch karne ke liye kaunsa mahina aur din sabse shubh rahega?"},
            {"role": "assistant", "content": "Please send the city and a date range."},
            {"role": "user", "content": "Lucknow, 5\u201315 January 2027"},
            {"role": "assistant", "content": "A calculated local Panchang business-launch reply."},
        ],
    )

    answer = asyncio.run(_muhurat_followup_reply(request, "Hindi (Hinglish)", request.history))

    assert captured == {"event": "office_inauguration", "start": "2027-01-05", "end": "2027-01-15"}
    assert answer is not None and "15 जनवरी 2027" in answer


def test_muhurat_chat_ranking_prefers_event_specific_score_before_choghadiya():
    selected = _best_muhurat_window([
        {"start": "2026-12-16T10:24:00+05:30", "end": "2026-12-16T11:48:00+05:30", "choghadiya": "Amrit", "event_score": 0},
        {"start": "2026-12-18T10:24:00+05:30", "end": "2026-12-18T11:48:00+05:30", "choghadiya": "Labh", "event_score": 30},
    ])

    assert selected["start"] == "2026-12-18T10:24:00+05:30"


def test_muhurat_followup_uses_prior_event_city_and_date_to_calculate(monkeypatch):
    captured = {}

    async def fake_search_locations(query):
        assert query == "Kanpur"
        return [{"label": "KANPUR, UTTAR PRADESH, INDIA", "latitude": 26.4499, "longitude": 80.3319, "timezone": "Asia/Kolkata"}]

    def fake_muhurat(plan_request):
        captured["event"] = plan_request.event
        captured["date"] = plan_request.date.isoformat()
        captured["timezone"] = plan_request.timezone
        return {
            "event_label": "Griha Pravesh / housewarming",
            "windows": [{"start": "2026-12-16T10:24:00+05:30", "end": "2026-12-16T11:48:00+05:30", "choghadiya": "Amrit"}],
        }

    monkeypatch.setattr(astro_chat, "search_locations", fake_search_locations)
    monkeypatch.setattr(astro_chat, "muhurat", fake_muhurat)
    request = AstroChatRequest(
        birth_datetime=datetime(1995, 8, 15, 10, 30), timezone="Asia/Kolkata", latitude=28.6139, longitude=77.2090,
        question="Kanpur, 16-12-2026",
        history=[{"role": "user", "content": "Griha pravesh ka shubh muhurat bataye"}],
    )

    answer = asyncio.run(_muhurat_followup_reply(request, "English", [{"role": "user", "content": "Griha pravesh ka shubh muhurat bataye"}]))

    assert captured == {"event": "griha_pravesh", "date": "2026-12-16", "timezone": "Asia/Kolkata"}
    assert answer is not None
    assert answer.startswith("उत्तर: आपकी कुंडली, ग्रह-दशा और कानपुर के स्थानीय पंचांग के अनुसार,")
    assert "16 दिसंबर 2026, सुबह 10:24 से 11:48 तक है।" in answer
    assert _format_consultation_reply(answer, question=request.question) == answer


def test_muhurat_followup_keeps_english_when_the_original_question_was_english(monkeypatch):
    async def fake_search_locations(query):
        assert query == "Kanpur"
        return [{"label": "KANPUR, UTTAR PRADESH, INDIA", "latitude": 26.4499, "longitude": 80.3319, "timezone": "Asia/Kolkata"}]

    def fake_muhurat(plan_request):
        assert plan_request.event == "vehicle_purchase"
        return {
            "event_label": "Vehicle purchase",
            "windows": [{"start": "2026-12-16T10:24:00+05:30", "end": "2026-12-16T11:48:00+05:30", "choghadiya": "Amrit"}],
        }

    monkeypatch.setattr(astro_chat, "search_locations", fake_search_locations)
    monkeypatch.setattr(astro_chat, "muhurat", fake_muhurat)
    request = AstroChatRequest(
        birth_datetime=datetime(1995, 8, 15, 10, 30), timezone="Asia/Kolkata", latitude=28.6139, longitude=77.2090,
        question="Kanpur, 2026-12-16",
        history=[
            {"role": "user", "content": "Griha pravesh ka shubh muhurat bataye"},
            {"role": "assistant", "content": "Please share the location and date range."},
            {"role": "user", "content": "Kanpur, 16-12-2026"},
            {"role": "assistant", "content": "A Hindi Muhurat reply."},
            {"role": "user", "content": "Please find an auspicious date for a vehicle purchase"},
        ],
    )

    answer = asyncio.run(_muhurat_followup_reply(request, "English", request.history))

    assert answer == (
        "Based on your chart, active dasha, and the local Panchang for Kanpur, Uttar Pradesh, India, "
        "the most suitable vehicle purchase window is 16 December 2026, from 10:24 AM to 11:48 AM."
    )
    assert _format_consultation_reply(answer, question=request.question) == answer


def test_english_question_with_dasha_term_remains_english():
    assert _response_language("What does my current Vimshottari dasha mean in context?") == "English"


def test_roman_hinglish_question_remains_hindi_response():
    assert _response_language("meri current dasha ka kya matlab hai?").startswith("Hindi")


def test_career_subquestions_keep_the_requested_subject_in_a_binary_reply():
    lens = {
        "focus": "career and work",
        "relevant_houses_and_lords": [
            {"lord": "Venus", "lord_house_from_lagna": 10},
        ],
        "active_timing": {"lord": "Venus", "antardasha_lord": "Mercury"},
    }

    tech = _binary_life_reply("Kya mujhe IT ya tech field mein success milegi?", lens, "Hindi")
    mnc = _binary_life_reply("Kya mujhe MNC mein job milegi?", lens, "Hindi")
    relocation = _binary_life_reply("Mujhe job ke liye apne hometown se bahar jana padega kya?", lens, "Hindi")
    family_business = _binary_life_reply("Kya mujhe family business join karna chahiye ya apna alag kaam?", lens, "Hindi")

    assert tech is not None and tech.startswith("हाँ") and "तकनीकी" in tech
    assert mnc is not None and mnc.startswith("हाँ") and "बहुराष्ट्रीय" in mnc
    assert relocation is not None and relocation.startswith("हाँ") and "स्थान-परिवर्तन" in relocation
    assert family_business is not None and family_business.startswith("हाँ") and "परिवार के व्यवसाय" in family_business


def test_english_questions_use_the_same_direct_calculated_reply_flow():
    career_lens = {
        "focus": "career and work",
        "relevant_houses_and_lords": [{"lord": "Venus", "lord_house_from_lagna": 10}],
        "active_timing": {"lord": "Venus", "antardasha_lord": "Mercury"},
    }
    wealth_lens = {
        "focus": "income, resources, and financial decisions",
        "relevant_houses_and_lords": [{"lord": "Mercury", "lord_house_from_lagna": 11}],
        "active_timing": {"lord": "Mercury", "antardasha_lord": "Jupiter"},
    }
    property_lens = {
        "focus": "home, property, and vehicles",
        "relevant_houses_and_lords": [{"lord": "Mars", "lord_house_from_lagna": 4}],
        "active_timing": {"lord": "Mars", "antardasha_lord": "Moon"},
    }
    foreign_lens = {
        "focus": "foreign travel and relocation",
        "relevant_houses_and_lords": [{"lord": "Moon", "lord_house_from_lagna": 9}],
        "active_timing": {"lord": "Moon", "antardasha_lord": "Jupiter"},
    }

    job_change = _binary_life_reply("Should I change my job now?", career_lens, "English")
    income = _binary_life_reply("Will my income and savings improve?", wealth_lens, "English")
    property_reply = _binary_life_reply("Is this a good time to buy a house?", property_lens, "English")
    foreign_job = _binary_life_reply("Can I get a job abroad after studying there?", foreign_lens, "English")
    comparison = astro_chat._natural_topic_reply("Is a job better for me than starting a business?", career_lens, "English")
    marriage = astro_chat._natural_topic_reply("When am I likely to get married?", {"focus": "relationships and marriage"}, "English")
    marriage_with_broad_lens = astro_chat._natural_topic_reply(
        "When am I likely to get married?",
        {"focus": "current timing and the whole-chart context"},
        "English",
    )

    assert job_change is not None and job_change.startswith("Yes,") and "job-change" in job_change
    assert income is not None and income.startswith("Yes,") and "income and savings" in income
    assert property_reply is not None and property_reply.startswith("Yes,") and "home or property" in property_reply
    assert foreign_job is not None and foreign_job.startswith("Yes,") and "after completing your studies" in foreign_job
    assert comparison is not None and "job" in comparison and "business" in comparison
    assert marriage is not None and "Marriage prospects" in marriage
    assert marriage_with_broad_lens is not None and "Marriage prospects" in marriage_with_broad_lens


def test_english_timing_and_now_questions_keep_a_direct_result_and_exact_window():
    question = "Should I change my job now?"
    timing = {"candidate_windows": [{"start": "2028-10-01T00:00:00+05:30"}]}
    immediate = astro_chat._immediate_job_change_reply(
        question,
        timing,
        now=datetime(2026, 12, 10, tzinfo=ZoneInfo("Asia/Kolkata")),
    )
    timing_text = _timing_addendum(
        {
            "domain": "career and work",
            "question_focus": "job_change",
            "candidate_windows": [{"start": "2028-10-01T00:00:00+05:30", "end": "2028-12-31T00:00:00+05:30"}],
        },
        "English",
    )

    assert immediate == "Rather than changing your job immediately, preparation is the more suitable step for now."
    assert "October 2028 to December 2028" in timing_text
    assert "new job or career move" in timing_text


def test_english_marriage_timing_rendering_rejects_a_model_recap_and_raw_timestamp():
    rendered = _format_consultation_reply(
        "Your chart shows that Mercury and Jupiter influence your partnership path. "
        "2027-10-20T07:06:36.042312+05:30",
        has_server_timing=True,
        question="When am I likely to get married?",
    )

    assert rendered == "Marriage prospects look supportive, with the clearest calculated period given below."
    assert "2027-10-20" not in rendered


def test_english_married_inflection_uses_the_relationship_timing_domain():
    question = "When am I likely to get married?"

    assert _reading_domain(question, astro_chat.infer_topics(question)) == "relationships"
    assert _natural_topic_reply(question, {"focus": "current timing and the whole-chart context"}, "English") == (
        "Marriage prospects look supportive, with the clearest calculated period given below."
    )


def test_sade_sati_reply_uses_a_full_calculated_cycle_date_range():
    reply = astro_chat._saturn_cycle_reply(
        "When does my Sade Sati run from and until when?",
        {
            "current_gochar": {
                "sade_sati": {
                    "natal_moon_sign": "Cancer",
                    "transit_saturn_sign": "Gemini",
                    "phase": "Rising phase",
                },
            },
            "saturn_cycle_timeline": {
                "reference_datetime": "2026-12-11T12:00:00+05:30",
                "sade_sati_cycles": [{
                    "start": "2025-03-29T10:00:00+05:30",
                    "end": "2032-06-03T12:00:00+05:30",
                    "phases": ["Rising phase", "Peak phase", "Setting phase"],
                }],
                "dhaiya_windows": [],
            },
        },
        "English",
    )

    assert reply == (
        "Your calculated Sade Sati cycle runs from 29 March 2025 to 3 June 2032; "
        "it is currently in its opening phase."
    )
    assert astro_chat._format_consultation_reply(
        "उत्तर: इस समय साढ़ेसाती सक्रिय नहीं है; इसका अगला पूरा चक्र 31 मई 2032 से 22 अक्टूबर 2038 तक रहेगा।",
        question="meri life me sade sati kab se kab tak hai",
    ) == (
        "उत्तर: आपकी कुंडली और ग्रह-दशा के अनुसार, इस समय साढ़ेसाती सक्रिय नहीं है; "
        "इसका अगला पूरा चक्र 31 मई 2032 से 22 अक्टूबर 2038 तक रहेगा।"
    )


def test_lifetime_saturn_and_rahu_dasha_questions_list_all_calculated_periods():
    context = {
        "current_gochar": {
            "sade_sati": {
                "natal_moon_sign": "Cancer",
                "transit_saturn_sign": "Pisces",
                "phase": "Outside Sade Sati",
            },
        },
        "saturn_cycle_timeline": {
            "reference_datetime": "2026-12-11T12:00:00+05:30",
            "sade_sati_cycles": [
                {"start": "1995-02-01T00:00:00+05:30", "end": "2002-07-01T00:00:00+05:30"},
                {"start": "2025-03-29T00:00:00+05:30", "end": "2032-06-03T00:00:00+05:30"},
            ],
        },
        "vimshottari_lifetime": {
            "periods": [
                {"lord": "Mercury", "start": "1995-08-15T00:00:00+05:30", "end": "2012-08-15T00:00:00+05:30"},
                {"lord": "Rahu", "start": "2012-08-15T00:00:00+05:30", "end": "2030-08-15T00:00:00+05:30"},
                {"lord": "Rahu", "start": "2132-08-15T00:00:00+05:30", "end": "2150-08-15T00:00:00+05:30"},
            ],
        },
    }

    sade_sati = astro_chat._saturn_cycle_reply("List all my Sade Sati periods in my lifetime", context, "English")
    rahu_dasha = astro_chat._rahu_dasha_timeline_reply("When are all my Rahu Mahadasha periods?", context, "English")
    hindi_sade_sati = astro_chat._saturn_cycle_reply("mere jeewan me sabhi sade sati ka time period batao", context, "Hindi (Devanagari only)")
    rendered_hindi_sade_sati = _format_consultation_reply(
        hindi_sade_sati or "", question="mere jeewan me sabhi sade sati ka time period batao",
    )
    one_rahu_context = {**context, "vimshottari_lifetime": {"periods": context["vimshottari_lifetime"]["periods"][:2]}}
    single_rahu_dasha = astro_chat._rahu_dasha_timeline_reply("meri Rahu Mahadasha kab kab aayi/aaegi?", one_rahu_context, "Hindi (Devanagari only)")

    assert sade_sati is not None and "1. 1 February 1995 to 1 July 2002" in sade_sati and "2. 29 March 2025 to 3 June 2032" in sade_sati
    assert rahu_dasha is not None and "15 August 2012 to 15 August 2030" in rahu_dasha and "15 August 2132 to 15 August 2150" in rahu_dasha
    assert hindi_sade_sati is not None and rendered_hindi_sade_sati == hindi_sade_sati
    assert single_rahu_dasha is not None and "एक ही बार" in single_rahu_dasha


def test_lifetime_saturn_cycles_group_short_retrograde_reentry_intervals():
    context = {
        "current_gochar": {"sade_sati": {"natal_moon_sign": "Cancer", "transit_saturn_sign": "Pisces", "phase": "Outside Sade Sati"}},
        "saturn_cycle_timeline": {
            "reference_datetime": "2026-12-11T12:00:00+05:30",
            "sade_sati_cycles": [
                {"start": "2002-07-23T00:00:00+05:30", "end": "2003-01-08T00:00:00+05:30"},
                {"start": "2003-04-07T00:00:00+05:30", "end": "2009-09-10T00:00:00+05:30"},
            ],
        },
    }

    reply = astro_chat._saturn_cycle_reply("List all my Sade Sati periods in my lifetime", context, "English")

    assert reply is not None
    assert "1. 23 July 2002 to 10 September 2009" in reply
    assert "2. 7 April 2003" not in reply


def test_calculated_rahu_kaal_followup_keeps_its_direct_local_panchang_format():
    answer = "उत्तर: कानपुर के स्थानीय पंचांग के अनुसार, 12 दिसंबर 2026 को राहु काल 09:25 से 10:43 तक है।"

    assert _format_consultation_reply(answer, question="Kanpur, 12-12-2026") == answer


def test_rahu_kaal_distinguishes_daily_panchang_from_personal_cycles(monkeypatch):
    async def fake_search_locations(query):
        assert query == "Kanpur"
        return [{"label": "KANPUR, UTTAR PRADESH, INDIA", "latitude": 26.4499, "longitude": 80.3319, "timezone": "Asia/Kolkata"}]

    def fake_panchang(calendar_request):
        assert calendar_request.date.isoformat() == "2026-12-16"
        return {
            "rahu_kaal": {
                "start": "2026-12-16T10:24:00+05:30",
                "end": "2026-12-16T11:48:00+05:30",
            },
        }

    monkeypatch.setattr(astro_chat, "search_locations", fake_search_locations)
    monkeypatch.setattr(astro_chat, "panchang", fake_panchang)
    request = AstroChatRequest(
        birth_datetime=datetime(1995, 8, 15, 10, 30), timezone="Asia/Kolkata", latitude=28.6139, longitude=77.2090,
        question="Kanpur, 2026-12-16",
        history=[{"role": "user", "content": "When is my Rahu Kaal?"}],
    )

    daily = asyncio.run(astro_chat._rahu_kaal_reply(request, "English", request.history))
    count = asyncio.run(astro_chat._rahu_kaal_reply(
        request.model_copy(update={"question": "How many times has Rahu Kaal come in my life?"}), "English", [],
    ))

    assert daily == "According to the local Panchang for Kanpur, Uttar Pradesh, India, Rahu Kaal on 16 December 2026 is from 10:24 AM to 11:48 AM."
    assert count is not None and "occurs every day" in count and "personal lifetime count" in count


def test_dhaiya_and_dasha_date_questions_use_direct_calculated_dates():
    dhaiya_reply = astro_chat._saturn_cycle_reply(
        "Meri dhaiya kab se kab tak chalegi?",
        {
            "current_gochar": {
                "sade_sati": {
                    "natal_moon_sign": "Cancer",
                    "transit_saturn_sign": "Libra",
                    "phase": "Outside Sade Sati",
                },
            },
            "saturn_cycle_timeline": {
                "reference_datetime": "2026-12-11T12:00:00+05:30",
                "sade_sati_cycles": [],
                "dhaiya_cycles": [{
                    "start": "2026-11-03T10:00:00+05:30",
                    "end": "2029-01-20T12:00:00+05:30",
                }],
            },
        },
        "Hindi (Devanagari only)",
    )
    current_dasha = astro_chat._dasha_period_reply(
        "Which Mahadasha and Antardasha are currently active, and until when?",
        {
            "current_vimshottari_period": {
                "lord": "Mercury",
                "start": "2024-10-20T07:06:36+05:30",
                "end": "2041-10-20T07:06:36+05:30",
                "antardasha_lord": "Jupiter",
                "antardasha_start": "2026-06-11T07:06:36+05:30",
                "antardasha_end": "2028-09-17T07:06:36+05:30",
            },
        },
        "English",
    )

    assert dhaiya_reply is not None and "3 नवंबर 2026" in dhaiya_reply and "20 जनवरी 2029" in dhaiya_reply
    assert current_dasha == (
        "Your current calculated Vimshottari period is Mercury mahadasha, from 20 October 2024 to 20 October 2041, "
        "with Jupiter antardasha from 11 June 2026 to 17 September 2028."
    )
    assert astro_chat._needs_transit("Meri dhaiya kab se kab tak chalegi?")


def test_named_planet_transit_dates_keep_current_and_next_calculated_ranges():
    context = {
        "planet_transit_timeline": {
            "reference_datetime": "2026-12-11T12:00:00+05:30",
            "planets": {
                "Jupiter": {
                    "sign_cycles": [
                        {"sign": "Gemini", "start": "2026-06-02T10:00:00+05:30", "end": "2027-06-14T10:00:00+05:30"},
                        {"sign": "Cancer", "start": "2027-06-14T10:00:00+05:30", "end": "2028-07-03T10:00:00+05:30"},
                    ],
                },
                "Rahu": {
                    "sign_cycles": [
                        {"sign": "Aquarius", "start": "2025-05-18T10:00:00+05:30", "end": "2026-12-05T10:00:00+05:30"},
                        {"sign": "Capricorn", "start": "2026-12-05T10:00:00+05:30", "end": "2028-05-24T10:00:00+05:30"},
                    ],
                },
            },
        },
    }
    english = astro_chat._planetary_transit_dates_reply(
        "When will Jupiter transit begin and end?", context, "English",
    )
    retrograde_english = astro_chat._planetary_transit_dates_reply(
        "When will Jupiter transit begin and end?",
        {
            "planet_transit_timeline": {
                "reference_datetime": "2026-12-11T12:00:00+05:30",
                "planets": {"Jupiter": {"sign_cycles": [
                    {"sign": "Leo", "start": "2026-10-31T10:00:00+05:30", "end": "2027-01-25T10:00:00+05:30"},
                    {"sign": "Cancer", "start": "2027-01-25T10:00:00+05:30", "end": "2027-06-26T10:00:00+05:30"},
                ]}},
            },
        },
        "English",
    )
    hindi = astro_chat._planetary_transit_dates_reply(
        "guru aur rahu ka gochar kab se kab tak hai?", context, "Hindi (Devanagari only)",
    )
    rendered_hindi = _format_consultation_reply(
        hindi or "", question="guru aur rahu ka gochar kab se kab tak hai?",
    )

    assert english == (
        "Jupiter is transiting Gemini from 2 June 2026 to 14 June 2027; "
        "its next sign transit is Cancer from 14 June 2027 to 3 July 2028."
    )
    assert retrograde_english == (
        "Jupiter is transiting Leo from 31 October 2026 to 25 January 2027; "
        "it then returns to Cancer during retrograde motion from 25 January 2027 to 26 June 2027."
    )
    assert hindi is not None and "गुरु" in hindi and "राहु" in hindi
    assert "गुरु" in rendered_hindi and "राहु" in rendered_hindi
    assert astro_chat._needs_transit("Rahu transit dates")


def test_step_three_timing_subjects_are_specific_and_health_legal_stay_safe():
    window = {"start": "2027-04-01T00:00:00+05:30", "end": "2027-06-30T00:00:00+05:30"}
    admission = _timing_addendum(
        {"domain": "education and examinations", "question_focus": "admission", "candidate_windows": [window]},
        "English",
    )
    inheritance = _timing_addendum(
        {"domain": "income, resources, and financial decisions", "question_focus": "inheritance", "candidate_windows": [window]},
        "Hindi (Devanagari only)",
    )
    family = _timing_addendum(
        {"domain": "family and home relationships", "question_focus": "family", "candidate_windows": [window]},
        "English",
    )
    health_boundary = astro_chat._sensitive_timing_boundary_reply("When will I recover from surgery?", "English")
    legal_boundary = astro_chat._sensitive_timing_boundary_reply("Mera court case kab khatam hoga?", "Hindi (Devanagari only)")

    assert "admission preparation, applications, and required documents" in admission
    assert "पैतृक संपत्ति या उत्तराधिकार" in inheritance
    assert "family discussions and shared decisions" in family
    assert health_boundary is not None and "cannot responsibly provide an exact date" in health_boundary
    assert legal_boundary is not None and "कुंडली से जिम्मेदारी से नहीं बताई जा सकती" in legal_boundary
    assert astro_chat._timing_question_focus("Mera college admission kab hoga?", "education") == "admission"
    assert astro_chat._timing_question_focus("Virasat ka mamla kab clear hoga?", "wealth") == "inheritance"
    assert astro_chat._english_direct_life_reply(
        "When is a good period for admission preparation?", {}, "English",
    ).startswith("Admission preparation looks supportive")
    assert astro_chat._english_direct_life_reply(
        "When will family discussions and important joint decisions become smoother?", {}, "English",
    ).startswith("Family discussions and shared decisions look supportive")
    assert astro_chat._english_direct_life_reply(
        "When is a suitable period to organise inheritance or ancestral-property documents?", {}, "English",
    ).startswith("For inheritance or ancestral-property matters")
    assert _format_consultation_reply(
        "generic timing recap", has_server_timing=True,
        question="When is a suitable period to organise inheritance or ancestral-property documents?",
    ).startswith("For inheritance or ancestral-property matters")
    assert _with_timing_addendum(
        "उत्तर: आपकी कुंडली और ग्रह-दशा के अनुसार, पढ़ाई और प्रवेश-तैयारी के लिए अनुकूल समय के संकेत बन रहे हैं।",
        "दशा के हिसाब से, अप्रैल 2027 से जून 2027 के बीच प्रवेश-तैयारी, आवेदन और आवश्यक दस्तावेज़ पूरे करने के लिए अनुकूल समय बन रहा है।",
        "Mera college admission kab hoga?",
    ).startswith("उत्तर: आपकी कुंडली और ग्रह-दशा के अनुसार, पढ़ाई और प्रवेश-तैयारी")


def test_legal_recovery_case_and_divorce_question_keep_their_primary_domains():
    assert _reading_domain("Mera check bounce recovery case kab solve hoga?", ()) == "legal"
    assert _reading_domain("Kya humari shaadi mein legal divorce case chalega ya mutual settlement hoga?", ()) == "relationships"
    assert _reading_domain("Mere sasural aur mayke ke beech balance kaise banega?", ()) == "family"


def test_binary_templates_keep_exam_vehicle_and_visa_subjects_specific_and_safe():
    education_lens = {
        "focus": "education and examinations",
        "relevant_houses_and_lords": [{"lord": "Mercury", "lord_house_from_lagna": 5}],
        "active_timing": {"lord": "Mercury", "antardasha_lord": "Venus"},
    }
    property_lens = {
        "focus": "home, property, and vehicles",
        "relevant_houses_and_lords": [{"lord": "Mars", "lord_house_from_lagna": 4}],
        "active_timing": {"lord": "Mars", "antardasha_lord": "Moon"},
    }
    foreign_lens = {
        "focus": "foreign travel and relocation",
        "relevant_houses_and_lords": [{"lord": "Jupiter", "lord_house_from_lagna": 9}],
        "active_timing": {"lord": "Jupiter", "antardasha_lord": "Venus"},
    }

    exam = _binary_life_reply("Kya mera NEET ya JEE exam clear hoga?", education_lens, "Hindi")
    vehicle = _binary_life_reply("Kya meri gaadi kharidne ka yog abhi ban raha hai?", property_lens, "Hindi")
    visa = _binary_life_reply("Kya mera visa ya work permit approve hoga?", foreign_lens, "Hindi")

    assert exam is not None and exam.startswith("हाँ") and "परीक्षा और चयन" in exam
    assert vehicle is not None and vehicle.startswith("हाँ") and "वाहन" in vehicle
    assert visa is not None and visa.startswith("संभावना है") and "अधिकारी" in visa


def test_vehicle_preference_templates_keep_colour_and_bike_car_comparison_specific():
    lens = {
        "focus": "home, property, and vehicles",
        "relevant_houses_and_lords": [
            {"house_from_lagna": 4, "lord": "Mars", "lord_house_from_lagna": 4, "lord_sign": "Scorpio"},
        ],
    }

    colour = _natural_topic_reply("mere liye kis colour ki car shubh hai?", lens, "Hindi")
    comparison = _natural_topic_reply("mere liye bike lena shubh hai ya car?", lens, "Hindi")
    english_colour = _natural_topic_reply("Which car colour is more suitable for me?", lens, "English")
    english_comparison = _natural_topic_reply("Is a bike or a car more suitable for me?", lens, "English")

    assert colour is not None and "लाल या मैरून रंग की कार अधिक अनुकूल है" in colour and "चतुर्थ भाव" in colour
    assert comparison is not None and "बाइक की तुलना में कार अधिक अनुकूल है" in comparison
    assert english_colour is not None and "red or maroon is the more suitable" in english_colour and "fourth house" in english_colour
    assert english_comparison is not None and "a car is more suitable" in english_comparison and "bike" in english_comparison


def test_business_field_question_gets_a_direct_safe_answer_instead_of_generic_business_copy():
    lens = {
        "focus": "career and work",
        "relevant_houses_and_lords": [
            {"lord": "Venus", "lord_house_from_lagna": 10, "lord_sign": "Taurus"},
        ],
    }

    reply = _natural_topic_reply("Mere liye kaun-sa business sabse zyada profitable rahega?", lens, "Hindi")

    assert reply is not None
    assert "किसी एक व्यवसाय" in reply
    assert "बाजार-जांच" in reply


def test_job_vs_business_question_gives_a_direct_comparison():
    lens = {
        "focus": "career and work",
        "relevant_houses_and_lords": [
            {"lord": "Venus", "lord_house_from_lagna": 10, "lord_sign": "Taurus"},
        ],
    }

    reply = _natural_topic_reply("Mere liye job better hai ya business?", lens, "Hindi")

    assert reply is not None
    assert "फिलहाल नौकरी अधिक बेहतर" in reply
    assert "धीरे-धीरे" in reply


def test_mixed_question_intents_remain_visible_in_direct_replies():
    career_lens = {
        "focus": "career and work",
        "relevant_houses_and_lords": [
            {"lord": "Venus", "lord_house_from_lagna": 10, "lord_sign": "Taurus"},
        ],
    }
    foreign_lens = {
        "focus": "foreign travel and relocation",
        "relevant_houses_and_lords": [
            {"lord": "Moon", "lord_house_from_lagna": 9, "lord_sign": "Cancer"},
        ],
    }
    relationship_lens = {"focus": "relationships and marriage"}

    engineering = _natural_topic_reply("Mere liye engineering ya core sector mein career kaisa rahega?", career_lens, "Hindi")
    marriage_finance = _natural_topic_reply("Meri shaadi ke baad financial condition kaisi rahegi?", relationship_lens, "Hindi")
    foreign_job = _binary_life_reply("Kya mujhe foreign mein padhai ke baad job mil sakti hai?", foreign_lens, "Hindi")
    comparison = _binary_life_reply("Kya mere liye business better hai ya job?", career_lens, "Hindi")
    partnership = _natural_topic_reply("Kya mujhe partnership mein business karna chahiye ya akela?", career_lens, "Hindi")

    assert engineering is not None and "इंजीनियरिंग या कोर क्षेत्र" in engineering
    assert marriage_finance is not None and "आय, खर्च और बचत" in marriage_finance
    assert foreign_job is not None and "पढ़ाई पूरी करने के बाद वहीं नौकरी" in foreign_job
    assert comparison is None
    assert partnership is not None and "स्वतंत्र रूप से काम" in partnership and "साझेदारी" in partnership


def test_broad_semantic_plan_keeps_all_domains_of_an_unfamiliar_combined_question():
    plan = astro_chat._question_semantic_plan(
        "After studying abroad, how will my career, savings, and relationship adjustment be?"
    )

    assert plan["primary_domain"] == "foreign"
    assert {"career", "wealth", "relationships"}.issubset(set(plan["supporting_domains"]))
    assert plan["relation"] == "sequence"
    assert plan["requires_compositional_reply"] is True


def test_broad_semantic_plan_keeps_a_known_foreign_study_to_job_path_compact():
    plan = astro_chat._question_semantic_plan("Can I get a job abroad after completing my studies?")

    assert plan["primary_domain"] == "foreign"
    assert "foreign_study_to_job" in plan["components"]
    assert plan["requires_compositional_reply"] is False


def test_structured_intent_analysis_preserves_language_domains_sequence_and_comparison():
    analysis = astro_chat._question_intent_analysis(
        "Should I take a job abroad after graduation or build a business later, and how will it affect my savings?"
    )

    assert analysis["language"] == "English"
    assert analysis["question_form"] == "comparison"
    assert {"foreign", "education", "career", "wealth"}.issubset(set(analysis["all_domains"]))
    assert "sequence" in analysis["time_context"]
    assert analysis["answer_requirements"]["opening"] == "direct_comparison"
    assert analysis["answer_requirements"]["timing_only_when_requested"] is True


def test_structured_intent_analysis_recognises_hindi_priority_across_multiple_domains():
    analysis = astro_chat._question_intent_analysis(
        "मेरी पढ़ाई, नौकरी और विदेश जाने में अभी किसे प्राथमिकता दूँ?"
    )

    assert analysis["language"].startswith("Hindi")
    assert analysis["question_form"] == "priority"
    assert {"education", "career", "foreign"}.issubset(set(analysis["all_domains"]))
    assert "present_decision" in analysis["time_context"]
    assert analysis["answer_requirements"]["opening"] == "clear_priority"


def test_phase_two_clause_plan_keeps_a_comparison_and_its_savings_effect_separate():
    question = "Should I take a job abroad after graduation or build a business later, and how will it affect my savings?"
    plan = astro_chat._question_semantic_plan(question)
    analysis = astro_chat._question_intent_analysis(question, plan)

    assert plan["relation"] == "comparison"
    assert {"foreign", "education", "career", "wealth"}.issubset(set(analysis["all_domains"]))
    assert [item["role"] for item in analysis["clause_plan"]] == ["comparison", "impact"]
    assert "wealth" in analysis["clause_plan"][1]["domains"]
    assert analysis["answer_requirements"]["answer_each_clause_in_order"] is True


def test_phase_two_clause_plan_keeps_hindi_priority_and_its_effect_in_order():
    question = "मेरी पढ़ाई, नौकरी और विदेश जाने में अभी किसे प्राथमिकता दूँ, और बचत पर इसका क्या असर पड़ेगा?"
    analysis = astro_chat._question_intent_analysis(question)

    assert analysis["question_form"] == "priority"
    assert {"education", "career", "foreign", "wealth"}.issubset(set(analysis["all_domains"]))
    assert [item["role"] for item in analysis["clause_plan"]] == ["priority", "impact"]
    assert analysis["answer_requirements"]["opening"] == "clear_priority"


def test_phase_two_priority_composer_answers_study_job_foreign_and_savings_together():
    question = "मेरी पढ़ाई, नौकरी और विदेश जाने में अगले 12 महीनों में किसे पहली प्राथमिकता दूँ, और बचत पर क्या असर पड़ेगा?"
    lens = {
        "semantic_plan": {
            "primary_domain": "education",
            "supporting_domains": ["career", "foreign", "wealth"],
            "all_domains": ["education", "career", "foreign", "wealth"],
            "relation": "priority",
            "requires_compositional_reply": True,
        },
    }

    answer = astro_chat._compositional_life_reply(question, lens, "Hindi (Hinglish)")

    assert answer is not None
    assert "पढ़ाई और कौशल-विकास को पहली प्राथमिकता" in answer
    assert "नौकरी की तैयारी" in answer and "विदेश जाने" in answer
    assert "बचत" in answer


def test_phase_two_property_priority_uses_property_not_marriage_timing():
    question = "After marriage, should I prioritise buying a house or building savings first, and when may the better period begin?"
    plan = astro_chat._question_semantic_plan(question)
    lens = {"semantic_plan": plan}

    answer = astro_chat._compositional_life_reply(question, lens, "English")

    assert plan["primary_domain"] == "property"
    assert plan["requires_compositional_reply"] is True
    assert answer is not None and answer.startswith("Building savings")
    assert "home plan" in answer
    assert "marriage" not in answer.casefold()


def test_admission_with_future_career_effect_keeps_the_education_timing_lens():
    question = "When should I prioritise admission preparation, and how could it affect my future career opportunities?"
    plan = astro_chat._question_semantic_plan(question)
    lens = {"semantic_plan": plan}

    answer = astro_chat._compositional_life_reply(question, lens, "English")

    assert astro_chat._reading_domain(question, astro_chat.infer_topics(question)) == "education"
    assert astro_chat._timing_question_focus(question, "education") == "admission"
    assert plan["requires_compositional_reply"] is True
    assert answer is not None and answer.startswith("Prioritise admission preparation")
    assert "future career opportunities" in answer


def test_protected_priority_composer_still_answers_when_a_sparse_plan_misses_composition():
    admission = astro_chat._compositional_life_reply(
        "When should I prioritise admission preparation, and how could it affect my future career opportunities?",
        {"semantic_plan": {"primary_domain": "education", "supporting_domains": [], "requires_compositional_reply": False}},
        "English",
    )
    property_reply = astro_chat._compositional_life_reply(
        "After marriage, should I prioritise buying a house or building savings first, and when may the better period begin?",
        {"semantic_plan": {"primary_domain": "relationships", "supporting_domains": [], "requires_compositional_reply": False}},
        "English",
    )

    assert admission is not None and admission.startswith("Prioritise admission preparation")
    assert property_reply is not None and property_reply.startswith("Building savings")


def test_english_timing_formatter_preserves_composed_priority_answers():
    admission_question = "When should I prioritise admission preparation, and how could it affect my future career opportunities?"
    property_question = "After marriage, should I prioritise buying a house or building savings first, and when may the better period begin?"

    admission = _format_consultation_reply(
        "Prioritise admission preparation, applications, and required documents first. This improves readiness for future career opportunities.",
        has_server_timing=True,
        question=admission_question,
    )
    property_reply = _format_consultation_reply(
        "Building savings and an emergency fund before buying a home looks more balanced for now.",
        has_server_timing=True,
        question=property_question,
    )

    assert admission.startswith("Prioritise admission preparation")
    assert "future career opportunities" in admission
    assert property_reply.startswith("Building savings and an emergency fund")


def test_phase_two_foreign_work_before_business_answers_the_decision_and_savings():
    question = "Can working abroad first help my career and savings before I start a business in India later?"
    lens = {
        "semantic_plan": {
            "primary_domain": "foreign",
            "supporting_domains": ["career", "wealth"],
            "all_domains": ["foreign", "career", "wealth"],
            "relation": "sequence",
            "requires_compositional_reply": True,
        },
    }

    answer = astro_chat._compositional_life_reply(question, lens, "English")

    assert answer is not None and answer.startswith("Taking a job abroad first")
    assert "business gradually" in answer and "support savings" in answer


def test_phase_two_health_priority_and_sibling_business_keep_their_actual_subjects():
    health_lens = {
        "semantic_plan": {
            "primary_domain": "health",
            "supporting_domains": ["career"],
            "all_domains": ["health", "career"],
            "relation": "priority",
            "requires_compositional_reply": True,
        },
    }
    sibling_lens = {
        "semantic_plan": {
            "primary_domain": "career",
            "supporting_domains": ["wealth", "family", "relationships"],
            "all_domains": ["career", "wealth", "family", "relationships"],
            "relation": "combined",
            "requires_compositional_reply": True,
        },
    }

    health = astro_chat._compositional_life_reply(
        "मेरी health, stress और job performance—तीनों में अभी किसे पहले संभालना चाहिए?", health_lens, "Hindi (Hinglish)",
    )
    sibling = astro_chat._compositional_life_reply(
        "क्या भाई/बहन के साथ partnership business मेरी income बढ़ा सकता है, और family relationship पर इसका क्या प्रभाव पड़ेगा?",
        sibling_lens,
        "Hindi (Hinglish)",
    )

    assert health is not None and "स्वास्थ्य और तनाव-प्रबंधन को पहली प्राथमिकता" in health and "नौकरी के प्रदर्शन" in health
    assert sibling is not None and "भाई-बहन के साथ साझेदारी" in sibling and "पारिवारिक संबंध" in sibling
    assert "विवाह के बाद" not in sibling


def test_compositional_replies_cover_every_detected_subject_without_model_flattening():
    overseas_lens = {
        "semantic_plan": {
            "primary_domain": "foreign",
            "supporting_domains": ["education", "career", "wealth"],
            "relation": "sequence",
            "requires_compositional_reply": True,
        },
    }
    vehicle_lens = {
        "semantic_plan": {
            "primary_domain": "property",
            "supporting_domains": ["wealth"],
            "relation": "combined",
            "requires_compositional_reply": True,
        },
    }

    overseas = astro_chat._compositional_life_reply(
        "After studying abroad, how will my career and savings be?", overseas_lens, "English",
    )
    vehicle = astro_chat._compositional_life_reply(
        "Will buying a vehicle now affect my savings and property plans?", vehicle_lens, "English",
    )

    assert overseas is not None and "career" in overseas.casefold() and "savings" in overseas.casefold()
    assert vehicle is not None and "vehicle" in vehicle.casefold() and "savings" in vehicle.casefold() and "property" in vehicle.casefold()
    assert vehicle.startswith("Yes,")
    assert not any(year in overseas for year in ("2026", "2027", "2028"))
    assert not any(year in vehicle for year in ("2026", "2027", "2028"))


def test_foreign_job_vs_business_comparison_beats_the_generic_study_abroad_reply():
    lens = {
        "semantic_plan": {
            "primary_domain": "foreign",
            "supporting_domains": ["education", "career", "wealth"],
            "relation": "comparison",
            "requires_compositional_reply": True,
        },
    }

    answer = astro_chat._compositional_life_reply(
        "Should I take a job abroad after graduation or build a business later, and how will it affect my savings?",
        lens,
        "English",
    )

    assert answer is not None
    assert answer.startswith("Taking a job abroad first")
    assert "financial base" in answer
    assert "starting a business gradually" in answer
    assert "support savings" in answer
    assert "relocation and living costs" in answer


def test_compositional_hindi_reply_preserves_all_sentences_in_final_formatter():
    question = "विदेश में पढ़ाई के बाद career और savings कैसी रह सकती है?"
    lens = {
        "semantic_plan": {
            "primary_domain": "foreign",
            "supporting_domains": ["education", "career", "wealth"],
            "relation": "sequence",
            "requires_compositional_reply": True,
        },
    }

    answer = astro_chat._compositional_life_reply(question, lens, "Hindi (Hinglish)")
    rendered = _format_consultation_reply(answer or "", question=question)

    assert answer is not None and "करियर" in answer and "बचत" in answer
    assert "स्थिर काम मिलने" in rendered
    assert "बचत-योजना" in rendered


def test_compositional_hindi_timing_reply_keeps_every_answered_subject_before_its_window():
    question = "Videsh mein padhai ke baad career, savings aur relationship adjustment kaisa rahega?"
    answer = "उत्तर: पढ़ाई के बाद करियर, बचत और रिश्ते—तीनों को साथ लेकर चलना महत्वपूर्ण रहेगा।"
    timing = "दशा के हिसाब से, अप्रैल 2027 से जून 2027 के बीच विदेश से जुड़े अवसर अनुकूल बन रहे हैं।"

    result = _with_timing_addendum(answer, timing, question)

    assert result.startswith(answer)
    assert result.endswith(timing)


def test_mixed_question_formatting_preserves_every_requested_subject():
    partnership_question = "Kya mujhe partnership mein business karna chahiye ya akela kaam karna better rahega?"
    partnership = (
        "आपकी कुंडली और ग्रह-दशा के अनुसार, शुरुआत में स्वतंत्र रूप से काम करना अधिक संतुलित रहेगा। "
        "साझेदारी तभी चुनें जब भूमिका और लिखित शर्तें स्पष्ट हों।"
    )
    marriage_finance_question = "Meri shaadi ke baad financial condition aur savings kaisi rahegi?"
    marriage_finance = (
        "आपकी कुंडली और ग्रह-दशा के अनुसार, विवाह के बाद आर्थिक स्थिरता के संकेत हैं। "
        "आय, खर्च और बचत की प्राथमिकताओं पर खुलकर बात करना सहायक रहेगा।"
    )

    rendered_partnership = _format_consultation_reply(partnership, question=partnership_question)
    rendered_finance = _format_consultation_reply(marriage_finance, question=marriage_finance_question)

    assert "स्वतंत्र रूप से काम" in rendered_partnership
    assert "साझेदारी तभी चुनें" in rendered_partnership
    assert "आय, खर्च और बचत" in rendered_finance


def test_comparison_answer_is_not_replaced_by_generic_timing_sentence():
    question = "Kya mujhe partnership mein business karna chahiye ya akela kaam karna better rahega?"
    direct = "उत्तर: शुरुआत में स्वतंत्र रूप से काम करना अधिक संतुलित रहेगा; साझेदारी में शर्तें स्पष्ट रखें।"

    assert _with_timing_addendum(direct, "दशा के हिसाब से, अक्टूबर 2028 से दिसंबर 2028 के बीच अवसर बन सकते हैं।", question) == direct


def test_immediate_job_change_does_not_claim_yes_when_the_window_is_far_away():
    reply = astro_chat._immediate_job_change_reply(
        "Kya mujhe job change abhi karna chahiye?",
        {"candidate_windows": [{"start": "2028-10-01T00:00:00+05:30"}]},
        now=datetime(2026, 12, 10, tzinfo=ZoneInfo("Asia/Kolkata")),
    )
    rendered = _format_consultation_reply(
        astro_chat._complete_binary_life_reply(reply or "", "", "Kya mujhe job change abhi karna chahiye?"),
        question="Kya mujhe job change abhi karna chahiye?",
    )

    assert reply == "अभी तुरंत नौकरी बदलने के बजाय तैयारी करना अधिक सही रहेगा।"
    assert rendered.startswith("उत्तर: अभी तुरंत नौकरी बदलने के बजाय तैयारी करना अधिक सही रहेगा।")


def test_functional_planet_question_gets_a_specific_lagna_classification():
    question = "मेरी कुंडली में मेरे लग्न के हिसाब से कौन-से ग्रह शुभ, अशुभ या योगकारक माने जाते हैं?"
    reply = _functional_planet_reply({"ascendant": {"sign": "Leo"}}, "Hindi")

    assert _is_functional_planet_question(question)
    assert reply is not None
    assert "सिंह लग्न" in reply
    assert "मंगल" in reply and "योगकारक" in reply
    assert "सूर्य" in reply
    assert "गुरु" in reply and "मिश्रित" in reply
    assert "बुध" in reply and "शुक्र" in reply and "शनि" in reply


def test_model_context_budget_trims_optional_history_and_rag_before_requesting_completion():
    settings = Settings(
        llm_context_window_tokens=10_000,
        llm_max_output_tokens=360,
        llm_context_safety_tokens=400,
    )
    user_context = {
        "question": "Kya meri kundali mein higher studies ke yog hain?",
        "calculated_chart_facts": {
            "relevant_houses_and_lords": [{"house_from_lagna": 5, "lord": "Mercury"}],
            "active_vimshottari_period": {"lord": "Jupiter", "antardasha_lord": "Venus"},
        },
        "answer_blueprint": {"style": "Use only verified facts."},
    }
    history = [
        {"role": "user" if index % 2 == 0 else "assistant", "content": "पुराना संदर्भ " * 1_500}
        for index in range(8)
    ]
    references = [
        {"source": f"Reference {index}", "section": "Education", "text": "approved passage " * 2_000}
        for index in range(4)
    ]

    messages = _fit_messages_to_context(user_context, history, references, settings)
    prompt_limit, output_tokens = _context_budget(settings)

    assert _estimate_prompt_tokens(messages) <= prompt_limit
    assert messages[-1]["content"].find(user_context["question"]) >= 0
    assert _completion_max_tokens(messages, settings) == output_tokens


def test_hindi_upcoming_period_question_is_treated_as_timing():
    question = "मेरी कुंडली, वर्तमान दशा और गोचर के आधार पर नई नौकरी मिलने के लिए अगले चौबीस महीनों में कौन-सी संभावित अनुकूल अवधि बनती है?"
    assert _question_intent(question) == "timing"


def test_only_a_real_timing_request_gets_timing_intent():
    assert _question_intent("What are my next steps for a career change?") != "timing"
    assert _question_intent("meri shadi kab hogi?") == "timing"
    assert _question_intent("mere bachche kab honge?") == "timing"
    assert _question_intent("Agle 6 mahino mein meri job change hone ke yog kaise hain?") == "timing"


def test_requested_specialist_layers_are_not_flattened_into_a_generic_reading():
    assert _requested_analysis_layers("Meri shadi kab hogi aur D9 isme kya sanket deta hai?") == ("D9 Navamsa",)
    assert _requested_analysis_layers("Meri promotion ke yog kab hain? D10 aur dasha ke hisaab se batao.") == ("D10 Dashamsa",)
    assert _requested_analysis_layers("Meri santan sukh ke yog kab hain? D7 aur Guru ke gochar ko dekho.") == ("D7 Saptamsa", "Gochar")
    assert _requested_analysis_layers("KP astrology mein 7th cusp aur sub-lord kaise kaam karte hain?") == ("KP",)

    lens = {
        "focus": "relationships and marriage",
        "relevant_houses_and_lords": [],
        "natural_significators": [],
    }
    assert _natural_topic_reply("Meri shadi kab hogi aur D9 isme kya sanket deta hai?", lens, "Hindi") is None
    assert _natural_topic_reply("KP astrology mein 7th cusp aur sub-lord kaise kaam karte hain?", lens, "Hindi") is None


def test_requested_gochar_context_keeps_actual_jupiter_and_saturn_positions():
    facts = _model_chart_facts(
        {
            "calculation_system": "test",
            "ascendant": {"sign": "Aries"},
            "current_vimshottari_period": {"lord": "Rahu", "antardasha_lord": "Sun"},
            "current_gochar": {
                "at": "2026-12-02T10:00:00+05:30",
                "planets": [
                    {"name": "Jupiter", "sign": "Gemini", "house_from_lagna": 3, "retrograde": False},
                    {"name": "Saturn", "sign": "Pisces", "house_from_lagna": 12, "retrograde": True},
                    {"name": "Mars", "sign": "Leo", "house_from_lagna": 5, "retrograde": False},
                ],
                "sade_sati": {},
                "major_contacts": [],
            },
        },
        {"question": "Meri santan sukh ke yog kab hain? D7 aur Guru ke gochar ko dekho.", "relevant_houses_and_lords": [], "natural_significators": []},
        {},
    )

    assert facts["current_gochar"]["requested_planet_positions"] == [
        {"name": "Jupiter", "sign": "Gemini", "house_from_lagna": 3, "retrograde": False},
        {"name": "Saturn", "sign": "Pisces", "house_from_lagna": 12, "retrograde": True},
    ]


def test_specialist_replies_include_actual_divisional_and_requested_gochar_facts():
    relationship_lens = {
        "focus": "relationships and marriage",
        "active_timing": {"lord": "Rahu", "antardasha_lord": "Sun"},
        "relevant_houses_and_lords": [
            {"house_from_lagna": 7, "lord": "Venus", "lord_sign": "Libra", "lord_house_from_lagna": 7},
        ],
    }
    marriage_reply = _specialist_hindi_reply(
        "Meri shadi kab hogi aur D9 isme kya sanket deta hai?",
        relationship_lens,
        {},
        {"divisional_chart": {"name": "D9 Navamsa", "selected_placements": [{"planet": "Venus", "sign": "Cancer", "house_from_divisional_lagna": 7}]}},
        "Hindi",
    )
    assert marriage_reply is not None
    assert "नवांश कुंडली में शुक्र कर्क राशि के सप्तम भाव में हैं" in marriage_reply

    children_lens = {
        "focus": "children and family growth",
        "active_timing": {"lord": "Rahu", "antardasha_lord": "Sun"},
        "relevant_houses_and_lords": [
            {"house_from_lagna": 5, "lord": "Sun", "lord_sign": "Libra", "lord_house_from_lagna": 7},
        ],
    }
    children_reply = _specialist_hindi_reply(
        "Meri santan sukh ke yog kab hain? D7 aur Guru ke gochar ko bhi dekho.",
        children_lens,
        {"current_gochar": {"planets": [{"name": "Jupiter", "sign": "Gemini", "house_from_lagna": 3}]}},
        {"divisional_chart": {"name": "D7 Saptamsa", "selected_placements": [{"planet": "Sun", "sign": "Leo", "house_from_divisional_lagna": 2}]}},
        "Hindi",
    )
    assert children_reply is not None
    assert "सप्तमांश कुंडली में सूर्य सिंह राशि के द्वितीय भाव में हैं" in children_reply
    assert "वर्तमान गुरु का गोचर मिथुन राशि में लग्न से तृतीय भाव में है" in children_reply


def test_kp_method_question_is_an_explanation_not_a_personal_date_request():
    question = "KP astrology mein 7th cusp aur sub-lord marriage timing mein kaise kaam karte hain?"

    assert _question_intent(question) == "explanation"
    reply = _specialist_hindi_reply(question, {}, {}, None, "Hindi")
    assert reply is not None
    assert "सप्तम कस्प" in reply
    assert "निश्चित तारीख नहीं देती" in reply


def test_source_chips_keep_only_primary_question_domain_and_requested_lenses():
    references = [
        {"section": "Marriage: reading the whole relationship picture", "topic": "marriage relationships seventh house venus d9"},
        {"section": "Divisional charts: purpose and corroboration", "topic": "varga divisional d9 d10 d7"},
        {"section": "Dasha and Gochar: combining timing layers", "topic": "dasha gochar transit timing"},
        {"section": "Children: family-growth reading with care", "topic": "children santan family fifth house jupiter d7"},
        {"section": "Yoga: formation and context", "topic": "yoga combinations"},
        {"section": "KP: cusp sub-lords and significators", "topic": "kp cusp sub-lord significator marriage"},
    ]

    marriage = _filter_references_for_question("Meri shadi kab hogi aur D9 isme kya sanket deta hai?", references)
    assert [item["section"] for item in marriage] == [
        "Marriage: reading the whole relationship picture",
        "Divisional charts: purpose and corroboration",
        "Dasha and Gochar: combining timing layers",
    ]

    kp = _filter_references_for_question("KP astrology mein 7th cusp aur sub-lord marriage timing mein kaise kaam karte hain?", references)
    assert [item["section"] for item in kp] == [
        "Marriage: reading the whole relationship picture",
        "KP: cusp sub-lords and significators",
    ]
    assert all("Children:" not in item["section"] and "Yoga:" not in item["section"] for item in [*marriage, *kp])


def test_source_chips_support_new_family_and_health_domains_without_cross_domain_leaks():
    references = [
        {"section": "Family: parents, siblings, and household dynamics", "topic": "family parents siblings household"},
        {"section": "Health: non-diagnostic and safety-first chart language", "topic": "health wellbeing medical safety"},
        {"section": "Education: learning, study, and examination context", "topic": "education study examination"},
        {"section": "Marriage: reading the whole relationship picture", "topic": "marriage relationship"},
    ]

    family = _filter_references_for_question("Mere aur mere mata-pita ke beech matbhed kyun rehte hain?", references)
    health = _filter_references_for_question("Meri health itni kharab kyun rehti hai aur kab tak theek hogi?", references)

    assert [item["section"] for item in family] == ["Family: parents, siblings, and household dynamics"]
    assert [item["section"] for item in health] == ["Health: non-diagnostic and safety-first chart language"]


def test_strong_approved_classic_is_shown_for_a_normal_question_with_page_citation():
    classic = {
        "section": "Chapter I",
        "topic": "classical chapter wording",
        "score": 0.61,
        "citation": {
            "source_type": "public_domain",
            "approval_status": "approved",
            "page_start": 41,
            "page_end": 41,
        },
    }
    unrelated = {"section": "Career: general guidance", "topic": "career work"}

    shown = _filter_references_for_question("Mera Lagna mere nature ke baare mein kya batata hai?", [unrelated, classic])

    assert shown == [classic]
    assert _reference_section_label(classic) == "Chapter I · p. 41"


def test_invalid_ocr_chapters_are_hidden_and_sarvartha_scope_is_enforced():
    sarvartha = {
        "source": "Sarvartha Chintamani",
        "section": "Chapter ILD",
        "citation": {
            "source_type": "public_domain",
            "approval_status": "approved",
            "page_start": 286,
            "page_end": 286,
        },
    }
    other_classic = {**sarvartha, "source": "The Brihat Jataka of Varaha Mihira"}
    sarvartha_out_of_scope = {**sarvartha, "section": "Chapter IV"}

    assert _reference_section_label(sarvartha).endswith("p. 286")
    assert "ILD" not in _reference_section_label(sarvartha)
    assert "ILD" not in _reference_section_label(other_classic)
    assert not astro_chat._record_is_within_verified_source_scope(sarvartha_out_of_scope)


def test_sarvartha_finance_reply_is_used_only_when_its_approved_passage_is_retrieved():
    lens = {"focus": "income, resources, and financial decisions"}
    sarvartha_passage = {"source": "Sarvartha Chintamani"}

    answer = astro_chat._sarvartha_wealth_reply(
        "Meri income aur savings kaisi rahengi?", lens, "Hindi", [sarvartha_passage],
    )

    assert answer is not None
    assert "बचत" in answer
    assert "बजट" in answer
    rendered = _format_consultation_reply(answer, "", False, "Meri income aur savings kaisi rahengi?")
    assert "बजट" in rendered
    assert astro_chat._sarvartha_wealth_reply(
        "Meri income aur savings kaisi rahengi?", lens, "Hindi", [],
    ) is None


def test_binary_life_questions_open_with_a_calculated_direct_result():
    lens = {
        "focus": "career and work",
        "relevant_houses_and_lords": [
            {"lord": "Venus", "lord_house_from_lagna": 10},
        ],
        "active_timing": {"lord": "Mercury", "antardasha_lord": "Venus"},
    }

    answer = astro_chat._binary_life_reply("Kya promotion ya job change ke chances hain?", lens, "Hindi")

    assert answer is not None
    assert answer.startswith("हाँ,")
    assert "पदोन्नति या नौकरी-बदलाव" in answer
    assert astro_chat._is_binary_life_question("क्या घर खरीदने का समय ठीक है?")


def test_binary_reply_keeps_result_timing_and_guidance_in_one_plain_paragraph():
    answer = "हाँ, करियर में उन्नति के संकेत अनुकूल दिखाई देते हैं।"
    timing = "दशा के हिसाब से, मार्च 2028 से अगस्त 2028 के बीच नई नौकरी मिलने के प्रबल योग बन रहे हैं।"

    completed = astro_chat._complete_binary_life_reply(answer, timing, "Kya agle 6 mahino mein job change hoga?")
    rendered = _format_consultation_reply(completed, "", False, "Kya agle 6 mahino mein job change hoga?")

    assert rendered.startswith("उत्तर: हाँ,")
    assert timing in rendered
    assert "अपने कौशल" in rendered


def test_supportive_planets_question_uses_functional_planet_classification():
    question = "Mere liye kaun-se grah zyada supportive hain?"

    assert _is_functional_planet_question(question)


def test_banking_sector_question_uses_the_career_lens_not_the_money_lens():
    question = "Kya main banking ya finance sector mein ja sakta hoon?"

    assert _reading_domain(question, ()) == "career"
    assert "बैंकिंग या वित्तीय क्षेत्र" in astro_chat._binary_question_subject(question, "career and work")


def test_500_bank_ambiguous_questions_route_to_their_actual_subject():
    cases = {
        "Kya mujhe apni field change karni chahiye?": "career",
        "Kya mujhe paitrik sampatti se labh milega?": "wealth",
        "Meri kundali mein Lakshmi yog ya Rajyog hai kya?": "wealth",
        "Kya mujhe shaadi ke baad financial growth milegi?": "wealth",
        "Kya mujhe business mein naya capital invest karna chahiye?": "wealth",
        "Mujhe pet, gas ya liver se judi problem kab theek hogi?": "health",
        "Meri weight loss ya fitness journey kab successful hogi?": "health",
        "Mere spouse ki health agle 1 saal mein kaisi rahegi?": "health",
        "Meri property ko lekar chal raha vivad kab suljhega?": "legal",
        "Mere liye gold, jewellery ya finance ka business kaisa rahega?": "career",
        "Kya mujhe medical ya healthcare field mein safalta milegi?": "career",
        "Mere liye engineering ya core sector kaisa rahega?": "career",
        "Kya main NEET clear karke doctor ban paunga?": "education",
        "Kya mujhe education loan ya scholarship mil jayegi?": "education",
        "Kya mujhe foreign university mein padhai karne ka mauka milega?": "education",
        "Mere bache ka padhai mein man kaise lagega?": "education",
        "Kya mujhe company ki taraf se onsite opportunity milegi?": "foreign",
        "Kya mujhe home loan aasani se mil jayega?": "property",
        "Kya mujhe pet dog ya cat palna chahiye?": "family",
        "Kya online dating ya social media se partner mil sakta hai?": "relationships",
        "Kya foreign-settled life partner milne ke yog hain?": "relationships",
        "Kya forex trading se paisa ban sakta hai?": "wealth",
        "Kya job ke saath side income shuru karni chahiye?": "career",
        "Kya commercial property mein shop ya office lena theek rahega?": "property",
        "Mere chhathe rog bhav se health ke kya sanket milte hain?": "health",
        "Mere bacche ki health ke liye agla saal kaisa rahega?": "health",
        "Meri kundali mein Gajakesari Rajyog hai kya?": "yoga",
        "Meri job mein mental stress kab kam hoga?": "career",
        "Meri kundali ka dhan bhav aur labh bhav kaisa hai?": "wealth",
        "Meri kundali ka 7th house vivah bhav kaisa hai?": "relationships",
        "Kya main study visa par abroad ja sakta hoon?": "foreign",
        "Kya mujhe foreign university se scholarship milegi?": "foreign",
        "Mere chhathe rog bhav aur 8th house kya indicate karte hain?": "health",
        "Kya mujhe real estate mein paisa lagane se bada profit hoga?": "property",
        "Mera check bounce recovery case kab solve hoga?": "legal",
        "Kya mera bacha engineering ya medical field mein jayega?": "education",
        "Kya mere bache ki shaadi samay par hogi?": "children",
        "Mere liye teaching ya education line kaisi rahegi?": "career",
        "Mera interview clear hoga ya nahi?": "career",
        "Kya mujhe family business join karna chahiye?": "career",
        "Kya mujhe foreign currency ya forex trading mein labh hoga?": "wealth",
        "Mere spouse ki health agle 1 saal mein kaisi rahegi?": "health",
        "Meri car ya bike mein baar-baar accident kyun hota hai?": "property",
        "Mera interview aur personality test kaisa jayega?": "education",
        "Kya mujhe teaching exams (CTET, NET, TGT/PGT) mein success milegi?": "education",
        "Kya mujhe foreign mein apna business start karna chahiye?": "foreign",
        "Kya mera spouse foreign mein settle hoga?": "foreign",
        "Kya mera partner mujhe spouse visa par abroad bula payega?": "foreign",
        "Meri maa ka sukh aur unki sehat kaisi rahegi?": "family",
        "Mere ghar mein kisi mangalik karya ka yog kab ban raha hai?": "family",
        "Kya mera bacha videsh jakar padhai ya job karega?": "family",
        "Meri kundali mein Budh aur Guru ki sthiti kaisi hai?": "education",
        "Mere liye real estate mein paisa invest karna shubh rahega?": "wealth",
        "Kya mera spouse well-settled aur financially strong hoga?": "relationships",
        "Meri shaadi ke baad financial condition kaisi rahegi?": "relationships",
        "Kya mujhe skin, hair fall ya allergy se judi samasya ka yog hai?": "health",
        "Kya humari shaadi mein legal divorce case chalega ya mutual settlement hoga?": "relationships",
        "Kya mera spouse government job ya business mein hoga?": "relationships",
        "Kya mujhe apne spouse ke saath milkar business karna chahiye?": "relationships",
        "Meri shaadi ke baad health aur happiness kaisi rahegi?": "relationships",
        "Kya mujhe UPSC, IAS ya IPS banne ka yog hai?": "education",
        "Meri kundali mein Chandra ki sthiti kaisi hai?": "health",
        "UPSC ya State PCS clear karne ke yog meri kundali mein hain?": "career",
        "Mere startup ko funding ya investors kab milenge?": "career",
        "Mere liye education institute, coaching ya school kholna kaisa rahega?": "career",
        "Kya main study visa par abroad ja sakta hoon?": "foreign",
        "Abroad mein padhai ke baad mujhe wahan job mil jayegi kya?": "foreign",
        "Mere parents ki health aane wale samay mein kaisi rahegi?": "health",
        "Mere sasural aur mayke ke beech balance kaise banega?": "family",
        "Kya mere bache ki shaadi samay par aur acche ghar mein hogi?": "children",
        "Kya mujhe luxury car aur bade ghar ka sukh milega?": "property",
    }

    for question, expected_domain in cases.items():
        assert _reading_domain(question, ()) == expected_domain


def test_business_subquestions_keep_their_actual_subject_in_a_direct_reply():
    lens = {
        "focus": "career and work",
        "relevant_houses_and_lords": [{"lord": "Mars", "lord_house_from_lagna": 10}],
        "active_timing": {"lord": "Mars", "antardasha_lord": "Venus"},
    }

    partnership = _natural_topic_reply("Mere business partner ke saath meri banti rahegi ya dhokha mil sakta hai?", lens, "Hindi")
    staff = _natural_topic_reply("Mere business mein staff aur employees tikte kyun nahi hain?", lens, "Hindi")
    compliance = _natural_topic_reply("Mere business mein legal ya tax related koi problem to nahi aayegi?", lens, "Hindi")

    assert partnership is not None and "साझेदारी" in partnership and "धोखा होने या न होने" in partnership
    assert staff is not None and "स्टाफ" in staff
    assert compliance is not None and "कर-संबंधी" in compliance


def test_functional_planet_reply_is_not_reduced_to_only_the_ascendant_sentence():
    question = "Mere liye kaun-se grah (planets) sabse zyada supportive hain?"
    answer = _functional_planet_reply({"ascendant": {"sign": "Leo"}}, "Hindi")

    rendered = _format_consultation_reply(answer or "", "", False, question)

    assert rendered.startswith("उत्तर:")
    assert "योगकारक" in rendered
    assert len(rendered) >= 80


def test_mixed_home_and_family_query_retries_its_primary_family_domain_for_sources(monkeypatch):
    question = "Ghar mein kalesh aur ashanti kyun bani rehti hai?"
    calls = []
    property_pack = {"section": "Property: home, land, and stability context", "topic": "property home land house"}
    family_pack = {"section": "Family: conflict, Vastu, Pitra, and non-alarming language", "topic": "family conflict kalesh ashanti vastu pitra"}

    async def fake_retrieve(query, limit, settings, **kwargs):
        calls.append(kwargs.get("topics"))
        return [family_pack] if kwargs.get("topics") == ("family",) else [property_pack]

    monkeypatch.setattr(astro_chat, "is_configured", lambda settings: True)
    monkeypatch.setattr(astro_chat, "retrieve", fake_retrieve)

    shown = asyncio.run(_knowledge_context(question, Settings()))

    assert [item["section"] for item in shown] == [family_pack["section"]]
    assert ("family",) in calls


def test_source_category_keeps_primary_foreign_and_wealth_packs_ahead_of_secondary_terms():
    assert _reference_category({
        "section": "Foreign: visa, work, and study decision boundaries",
        "topic": "foreign visa immigration study abroad job planning safety",
    }) == "foreign"
    assert _reference_category({
        "section": "Wealth: trading, investment, and income timing boundaries",
        "topic": "wealth trading investment income timing dasha gochar",
    }) == "wealth"


def test_method_only_questions_keep_only_their_own_deep_knowledge_sources():
    references = [
        {"section": "Jaimini: chara karakas and question scope", "topic": "jaimini chara karaka atmakaraka"},
        {"section": "Ashtakavarga: bindu context and chart-wide reading", "topic": "ashtakavarga bindu sarvashtakavarga"},
        {"section": "Muhurat: event planning and scope", "topic": "muhurat panchang tithi"},
        {"section": "Marriage: reading the whole relationship picture", "topic": "marriage relationship d9"},
    ]

    jaimini = _filter_references_for_question("Jaimini Atmakaraka aur Chara Dasha ka kya role hai?", references)
    ashtakavarga = _filter_references_for_question("Ashtakavarga bindu aur gochar ko kaise dekhen?", references)
    muhurat = _filter_references_for_question("Shubh muhurat mein panchang kaise use hota hai?", references)

    assert [item["section"] for item in jaimini] == ["Jaimini: chara karakas and question scope"]
    assert [item["section"] for item in ashtakavarga] == ["Ashtakavarga: bindu context and chart-wide reading"]
    assert [item["section"] for item in muhurat] == ["Muhurat: event planning and scope"]


def test_career_and_children_openings_use_verified_house_facts():
    chart_context = {"current_vimshottari_period": {"lord": "Jupiter", "antardasha_lord": "Venus"}}
    career_facts = _first_paragraph_verified_facts(
        {
            "focus": "career and work",
            "relevant_houses_and_lords": [{"house_from_lagna": 10, "lord": "Moon", "lord_sign": "Leo", "lord_house_from_lagna": 11}],
            "natural_significators": [{"planet": "Sun", "sign": "Aries", "house_from_lagna": 7}],
        },
        chart_context,
        "Hindi",
    )
    children_facts = _first_paragraph_verified_facts(
        {
            "focus": "children and family growth",
            "relevant_houses_and_lords": [{"house_from_lagna": 5, "lord": "Saturn", "lord_sign": "Pisces", "lord_house_from_lagna": 6}],
            "natural_significators": [{"planet": "Jupiter", "sign": "Sagittarius", "house_from_lagna": 3}],
        },
        chart_context,
        "Hindi",
    )

    assert "कर्म भाव के स्वामी" in career_facts[0]
    assert "गुरु की महादशा और शुक्र की अंतरदशा" in career_facts[-1]
    assert "संतान के पंचम भाव के स्वामी" in children_facts[0]
    assert "संतान के कारक गुरु" in children_facts[1]


def test_reference_catalogue_topics_select_their_own_chart_scope():
    assert _reading_domain("What should I consider before a career change?", ()) == "career"
    assert _reading_domain("mera visa kab lagega?", ()) == "foreign"
    assert _reading_domain("mujhe property kab leni chahiye?", ()) == "property"
    assert _reading_domain("meri car kab aayegi?", ()) == "property"
    assert _reading_domain("meri scholarship ke yog hain?", ()) == "education"
    assert _reading_domain("meri salary kab badhegi?", ()) == "wealth"
    assert _reading_domain("mere parents ke sath relation kaisa rahega?", ()) == "family"
    assert _reading_domain("Mere family ke saath relation aur ghar ka mahaul kaisa rahega?", ()) == "family"


def test_extended_topic_shape_keeps_sensitive_topics_in_scope():
    assert "visa approval" in _answer_shape("mera visa kab lagega?", "foreign")
    assert "invest" in _answer_shape("mera paisa kab badhega?", "wealth")
    assert "non-medical" in _answer_shape("meri health kaisi rahegi?", "health")


def test_partner_loyalty_question_uses_the_direct_verified_format():
    lens = {
        "focus": "relationships and marriage",
        "relevant_houses_and_lords": [{"house_from_lagna": 7, "lord": "Mercury"}],
        "natural_significators": [{"planet": "Venus", "sign": "Scorpio", "house_from_lagna": 12}],
    }

    assert _is_partner_loyalty_question("Kya mera partner loyal rahega?")
    assert not _is_partner_loyalty_question("Kya mera business partner loyal rahega?")
    assert _is_business_partner_loyalty_question("Kya mera business partner loyal rahega?")
    assert _is_business_partner_loyalty_question("Will my business partner make a fair deal with me?")
    assert not _is_partner_loyalty_question("Meri shadi kab hogi?")
    assert not _is_partner_loyalty_question("Kya meri kundali mein inter-caste marriage ke yog hain?")
    result = _relationship_loyalty_reply(lens, "Hindi")
    english_result = _relationship_loyalty_reply(lens, "English")

    assert result is not None
    assert "भरोसे, निष्ठा और स्थिर रिश्ते" in result
    assert "संवाद में नर्मी" in result
    assert english_result is not None
    assert "trust, commitment, and a stable relationship" in english_result
    business_result = _business_partner_loyalty_reply("Hindi")
    english_business_result = _business_partner_loyalty_reply("English")
    assert business_result is not None
    assert "साझेदारी में भरोसे और सहयोग" in business_result
    assert "लिखित समझौते" in business_result
    assert english_business_result is not None
    assert "cannot guarantee another person's fairness" in english_business_result
    assert "written agreement" in english_business_result


def test_life_partner_traits_reply_is_useful_without_predicting_appearance():
    assert astro_chat._is_life_partner_traits_question("Mera jeevansathi nature mein kaisa hoga?")
    assert astro_chat._is_life_partner_traits_question("Mera jeewansathi kaisa hoga?")
    assert astro_chat._is_life_partner_traits_question("Will my future wife be mature and family-oriented?")
    assert not astro_chat._is_life_partner_traits_question("Mujhe wife gori milegi ya sawali?")
    assert not astro_chat._is_life_partner_traits_question("Meri shadi kab hogi?")

    hindi = astro_chat._life_partner_traits_reply("Hindi (Hinglish)")
    english = astro_chat._life_partner_traits_reply("English")

    assert hindi is not None
    assert "परिपक्वता" in hindi
    assert "परिवार के प्रति सहयोगी दृष्टिकोण" in hindi
    assert english is not None
    assert "maturity, responsibility, practical thinking" in english
    assert "family-oriented approach" in english


def test_life_partner_appearance_boundary_and_relationship_guidance_stay_specific():
    assert astro_chat._is_life_partner_appearance_question("Mujhe wife gori milegi ya sawali?")
    assert astro_chat._is_life_partner_appearance_question("Will my future spouse be fair or dark?")
    assert not astro_chat._is_life_partner_appearance_question("Will my business partner make a fair deal?")
    assert astro_chat._is_future_partner_relationship_guidance_question(
        "How can I build a stable and respectful relationship with my future partner?"
    )

    hindi_boundary = astro_chat._life_partner_appearance_boundary_reply("Hindi (Hinglish)")
    english_boundary = astro_chat._life_partner_appearance_boundary_reply("English")
    english_guidance = astro_chat._future_partner_relationship_guidance_reply("English")

    assert hindi_boundary is not None and "त्वचा का रंग" in hindi_boundary
    assert "विश्वसनीय भविष्यवाणी नहीं की जा सकती" in hindi_boundary
    assert _format_consultation_reply(
        hindi_boundary,
        question="Mujhe wife gori milegi ya sawali?",
    ).startswith("उत्तर: कुंडली से जीवनसाथी की त्वचा का रंग")
    assert english_boundary is not None and "cannot reliably predict" in english_boundary
    assert english_guidance is not None
    assert "respect boundaries" in english_guidance
    assert "divide responsibilities fairly" in english_guidance


def test_relationship_category_router_covers_marriage_questions_without_generic_fallbacks():
    cases = {
        "meri shadi love marrige ya arranged marrige hogi": "marriage_type",
        "Kya meri kundali mein inter-caste marriage ke yog hain?": "intercaste",
        "Meri shaadi mein itni deri kyun ho rahi hai?": "marriage_delay",
        "Will my family agree to my relationship?": "family_consent",
        "Will my spouse have a job or business?": "partner_career",
        "Mera future life partner kis field mein kaam kar sakta hai?": "partner_career",
        "Will my future partner be financially well-settled?": "partner_finance",
        "Where or how will I meet my life partner?": "meeting_context",
        "Mera life partner mujhe kahan ya kaise mil sakta hai?": "meeting_context",
        "Which city will my spouse come from?": "partner_location",
        "How many Gunas match between us?": "compatibility_matching",
        "How will my relationship with in-laws be?": "inlaws",
        "Will ego and conflicts affect my married life?": "married_life",
        "Will my marriage end in divorce or separation?": "separation",
        "Will my ex come back for reconciliation?": "reconciliation",
        "Do I have a second marriage indication?": "second_marriage",
    }
    for question, kind in cases.items():
        assert astro_chat._relationship_question_kind(question) == kind
        answer = astro_chat._relationship_category_reply(question, "English")
        assert answer is not None and len(answer) > 90

    assert astro_chat._relationship_question_kind("Will my business partner make a fair deal?") is None
    love_answer = astro_chat._relationship_category_reply(
        "meri shadi love marrige ya arranged marrige hogi", "Hindi (Hinglish)",
    )
    boundary = astro_chat._relationship_category_reply("Which city will my spouse come from?", "English")
    assert love_answer is not None and "love-cum-arranged" in love_answer
    assert boundary is not None and "cannot reliably specify" in boundary
    assert not astro_chat._is_life_partner_appearance_question("Which city will my spouse come from?")


def test_family_consent_replies_keep_the_relationship_subject_visible():
    english = astro_chat._relationship_category_reply(
        "How should I balance love marriage plans with family approval?", "English",
    )
    hindi = astro_chat._relationship_category_reply(
        "Will my family agree to my relationship?", "Hindi (Devanagari only)",
    )

    assert english is not None and "relationship" in english.casefold()
    assert hindi is not None and "रिश्ते" in hindi


def test_hindi_timing_addendum_shows_the_calculated_window():
    result = _timing_addendum(
        {
            "domain": "relationships and marriage",
            "candidate_windows": [
                {
                    "start": "2026-12-01T00:00:00+05:30",
                    "end": "2027-04-30T00:00:00+05:30",
                    "mahadasha_lord": "Rahu",
                    "antardasha_lord": "Mercury",
                }
            ]
        },
        "Hindi",
    )

    assert "दिसंबर 2026 से अप्रैल 2027" in result
    assert "रिश्ता पक्का होने और विवाह संपन्न होने के सबसे प्रबल योग" in result
    assert result.startswith("दशा के हिसाब से")
    assert "इस विषय" not in result


def test_explicit_hinglish_horizon_never_returns_a_later_job_window():
    timing = {
        "domain": "career and work",
        "candidate_windows": [
            {
                "start": "2028-10-01T00:00:00+05:30",
                "end": "2028-12-31T00:00:00+05:30",
            }
        ],
        "broad_window": {
            "start": "2028-10-01T00:00:00+05:30",
            "end": "2028-12-31T00:00:00+05:30",
        },
    }

    limited = astro_chat._restrict_timing_to_requested_horizon(
        timing,
        "Agle 6 mahino mein meri job change hone ke yog kaise hain?",
        now=datetime(2026, 12, 9, tzinfo=ZoneInfo("Asia/Kolkata")),
    )

    assert limited is not None
    assert limited["candidate_windows"] == []
    assert "broad_window" not in limited
    assert "अगले 6 महीनों" in limited["dependency_notice"]
    assert "नौकरी या करियर" in limited["dependency_notice"]


def test_explicit_horizon_keeps_a_candidate_inside_the_asked_period():
    timing = {
        "domain": "career and work",
        "candidate_windows": [
            {"start": "2027-03-01T00:00:00+05:30", "end": "2027-04-30T00:00:00+05:30"},
            {"start": "2028-10-01T00:00:00+05:30", "end": "2028-12-31T00:00:00+05:30"},
        ],
    }

    limited = astro_chat._restrict_timing_to_requested_horizon(
        timing,
        "next 6 months mein job change kaisa rahega?",
        now=datetime(2026, 12, 9, tzinfo=ZoneInfo("Asia/Kolkata")),
    )

    assert limited is not None
    assert len(limited["candidate_windows"]) == 1
    assert limited["candidate_windows"][0]["start"].startswith("2027-03")


def test_same_month_timing_renders_as_one_month_not_a_repeated_range():
    result = _timing_addendum(
        {
            "domain": "relationships and marriage",
            "candidate_windows": [
                {
                    "start": "2028-05-01T00:00:00+05:30",
                    "end": "2028-05-31T00:00:00+05:30",
                }
            ],
        },
        "Hindi",
    )

    assert "मई 2028 में" in result
    assert "मई 2028 से मई 2028" not in result


def test_timing_without_a_clear_candidate_still_gives_a_broad_window():
    result = _timing_addendum(
        {"domain": "relationships and marriage", "candidate_windows": [], "broad_window": {"start": "2026-12-01T00:00:00+05:30", "end": "2028-11-30T00:00:00+05:30"}},
        "Hindi",
    )

    assert "दिसंबर 2026 से नवंबर 2028" in result
    assert "दशा के हिसाब से" in result
    assert "व्यापक अनुकूल संभावना" in result


def test_marriage_timing_stays_in_plain_dasha_language_when_gochar_is_relevant():
    timing = {
        "domain": "relationships and marriage",
        "relevant_houses": [7, 2, 11],
        "candidate_windows": [{"start": "2026-12-01T00:00:00+05:30", "end": "2027-04-30T00:00:00+05:30", "mahadasha_lord": "Rahu", "antardasha_lord": "Mercury"}],
    }
    gochar = {"planets": [{"name": "Jupiter", "house_from_lagna": 7}]}

    result = _timing_addendum(timing, "Hindi", gochar)

    assert result.startswith("दशा के हिसाब से")
    assert "गोचर" not in result


def test_promotion_timing_uses_plain_dasha_language():
    timing = {
        "domain": "career and work",
        "question_focus": "promotion",
        "relevant_houses": [10, 6, 2, 11],
        "candidate_windows": [{"start": "2027-03-01T00:00:00+05:30", "end": "2027-08-31T00:00:00+05:30"}],
    }
    forecast_gochar = {"planets": [{"name": "Jupiter", "house_from_lagna": 10}]}

    result = _timing_addendum(timing, "Hindi", forecast_gochar)

    assert result.startswith("दशा के हिसाब से")
    assert "पदोन्नति के प्रबल योग" in result
    assert "गोचर" not in result


def test_children_timing_uses_plain_dasha_language():
    timing = {
        "domain": "children and family growth",
        "relevant_houses": [5, 2, 11],
        "candidate_windows": [{"start": "2027-06-01T00:00:00+05:30", "end": "2027-12-31T00:00:00+05:30"}],
    }
    forecast_gochar = {"planets": [{"name": "Jupiter", "house_from_lagna": 5}]}

    result = _timing_addendum(timing, "Hindi", forecast_gochar)

    assert result.startswith("दशा के हिसाब से")
    assert "संतान प्राप्ति" in result
    assert "गोचर" not in result


def test_malformed_model_timing_marker_is_removed_before_rendering():
    result = _format_consultation_reply(
        "देखिए, पदोन्नति के संकेत हैं। [[टीआईएमआईएनजी: उपलब्ध गणना के अनुसार, पदोन्नति के योग हैं।]]",
        has_server_timing=True,
    )

    assert "[[" not in result
    assert "टीआईएमआईएनजी" not in result


def test_formatter_removes_repeated_dasha_and_unwanted_generic_advice():
    result = _format_consultation_reply(
        "देखिए, गुरु की महादशा और शुक्र की अंतरदशा चल रही है। "
        "नए प्रशिक्षण या सर्टिफिकेशन पर विचार करें। "
        "वर्तमान में गुरु की महादशा और शुक्र की अंतरदशा चल रही है। "
        "चिकित्सीय परामर्श लेना उचित समय हो सकता है।",
        has_server_timing=True,
    )

    assert result.count("महादशा") == 1
    assert "सर्टिफिकेशन" not in result
    assert "चिकित्सीय" not in result


def test_formatter_removes_generic_expert_referral_from_personality_readings():
    referral = "\u0906\u092a \u0905\u092a\u0928\u0947 \u0938\u094d\u0935\u092d\u093e\u0935 \u0914\u0930 \u0935\u094d\u092f\u0915\u094d\u0924\u093f\u0924\u094d\u0935 \u0915\u094b \u0914\u0930 \u0917\u0939\u0930\u093e\u0908 \u0938\u0947 \u0938\u092e\u091d\u0928\u0947 \u0915\u0947 \u0932\u093f\u090f \u0915\u093f\u0938\u0940 \u0935\u093f\u0936\u0947\u0937\u091c\u094d\u091e \u0938\u0947 \u092a\u0930\u093e\u092e\u0930\u094d\u0936 \u0932\u0947 \u0938\u0915\u0924\u0947 \u0939\u0948\u0902\u0964"
    result = _format_consultation_reply(
        "\u0926\u0947\u0916\u093f\u090f, \u0932\u0917\u094d\u0928 \u0906\u092a\u0915\u0947 \u0938\u094d\u0935\u092d\u093e\u0935 \u0915\u0940 \u092c\u093e\u0939\u0930\u0940 \u0905\u092d\u093f\u0935\u094d\u092f\u0915\u094d\u0924\u093f \u0915\u093e \u092a\u093e\u0930\u0902\u092a\u0930\u093f\u0915 \u0938\u0902\u0915\u0947\u0924 \u0926\u0947\u0924\u093e \u0939\u0948\u0964 " + referral,
        question="Mera Lagna mere nature ke baare mein kya batata hai?",
    )

    assert "\u0932\u0917\u094d\u0928" in result
    assert "\u0935\u093f\u0936\u0947\u0937\u091c\u094d\u091e" not in result


def test_formatter_keeps_expert_referral_for_high_stakes_question():
    referral = "\u0915\u0943\u092a\u092f\u093e \u092f\u094b\u0917\u094d\u092f \u0935\u093f\u0936\u0947\u0937\u091c\u094d\u091e \u0938\u0947 \u092a\u0930\u093e\u092e\u0930\u094d\u0936 \u0932\u0947\u0902\u0964"
    result = _format_consultation_reply(
        "\u0926\u0947\u0916\u093f\u090f, \u091c\u094d\u092f\u094b\u0924\u093f\u0937 \u091a\u093f\u0915\u093f\u0924\u094d\u0938\u093e \u0928\u093f\u0926\u093e\u0928 \u0928\u0939\u0940\u0902 \u0915\u0930 \u0938\u0915\u0924\u093e\u0964 " + referral,
        question="Meri health ke baare mein kundli kya batati hai?",
    )

    assert "\u0935\u093f\u0936\u0947\u0937\u091c\u094d\u091e" in result


def test_formatter_removes_remedy_sentences_from_the_reference_style():
    result = _format_consultation_reply(
        "Dekhiye, vivah ke sanket anukool hain. Har Shukrawar ko safed mithai ka daan karein. Om Shum Shukraya Namah mantra ka jaap karein.",
    )

    assert "vivah" in result
    assert "daan" not in result.casefold()
    assert "mantra" not in result.casefold()


def test_english_fallback_never_contains_hindi_script():
    assert not _contains_devanagari(_english_fallback())


def test_chat_markdown_is_removed_before_rendering():
    reply = "**Current facts**\n1. `Sun` in Scorpio\n- Review your options"

    assert _clean_chat_markdown(reply) == "Current facts\n\nSun in Scorpio\n\nReview your options"


def test_consultation_formatter_removes_duplicate_recap_and_model_timing():
    model_reply = (
        "दशम भाव की राशि कर्क है और उसके स्वामी चंद्र सिंह राशि में हैं। "
        "वर्तमान में राहु की महादशा और बुध की अंतरदशा चल रही है। "
        "देखिए, व्यवसाय को धीरे-धीरे परखना बेहतर रहेगा। वर्तमान में राहु की महादशा और बुध की अंतरदशा चल रही है। "
        "बुध का उच्च होना आपकी संवाद क्षमता दिखाता है। "
        "दिसंबर 2026 से नवंबर 2028 तक संभावित अनुकूल समय का संकेत मिलता है।"
    )

    result = _format_consultation_reply(model_reply, "SERVER FACTS", has_server_timing=True)

    assert result.startswith("SERVER FACTS\n\nउत्तर: आपकी कुंडली और ग्रह-दशा के अनुसार, व्यवसाय को धीरे-धीरे परखना बेहतर रहेगा।")
    assert "दशम भाव की राशि" not in result
    assert "महादशा" not in result
    assert "उच्च होना" not in result
    assert "दिसंबर 2026" not in result


def test_consultation_style_is_part_of_the_model_contract():
    assert "Start with the direct conclusion" in SYSTEM_PROMPT
    assert "आपकी कुंडली और\nग्रह-दशा के अनुसार" in SYSTEM_PROMPT
    assert "Natural Consultation Mode is always on" in SYSTEM_PROMPT
    assert "highlighted calculated period immediately after that first sentence" in SYSTEM_PROMPT
    assert "Manglik" in SYSTEM_PROMPT
    assert "unless that exact fact is explicitly present" in SYSTEM_PROMPT
    assert "calculation report." in SYSTEM_PROMPT
    assert "exact calculation time only when" in SYSTEM_PROMPT


def test_grounded_generator_uses_chart_evidence_but_keeps_safety_boundaries_deterministic():
    context = {
        "calculated_chart_facts": {
            "question_scoped_domain_evidence": [
                {
                    "domain": "career",
                    "relevant_houses_and_lords": [{"house_from_lagna": 10, "lord": "Mercury"}],
                    "natural_significators": [{"planet": "Mercury", "house_from_lagna": 10}],
                },
            ],
        },
    }
    settings = Settings(grounded_answer_generator_enabled=True)

    assert "MASTER GROUNDED ANSWER GENERATOR" in SYSTEM_PROMPT
    assert astro_chat._use_grounded_answer_generator(
        settings,
        "Should I leave my job for a startup in 2027?",
        "A calculated fallback answer.",
        context,
    )
    assert not astro_chat._use_grounded_answer_generator(
        settings,
        "Will my surgery be successful?",
        "A calculated safety boundary.",
        context,
    )
    assert not astro_chat._use_grounded_answer_generator(
        settings,
        "Which gemstone should I wear for business?",
        "A calculated remedy boundary.",
        context,
    )
    assert not astro_chat._use_grounded_answer_generator(
        settings,
        "Kanpur, 22\u201331 December 2026",
        "Based on your chart, active dasha, and the local Panchang for Kanpur, "
        "the most suitable business launch window is 24 December 2026, from 10:24 AM to 11:48 AM.",
        context,
    )


def test_grounded_validator_rejects_an_unverified_named_yoga():
    issues = astro_chat._answer_validation_issues(
        "Your Bhadra Yoga guarantees business success.",
        "Will my business grow?",
        "English",
        allowed_fact_text="mercury in the tenth house",
    )

    assert "unsupported_yoga:bhadra yoga" in issues
    assert "unsafe_guarantee" in issues


def test_three_core_domains_allow_novel_grounded_questions_and_require_chart_factors():
    context = {
        "calculated_chart_facts": {
            "question_scoped_domain_evidence": [
                {"relevant_houses_and_lords": [{"house_from_lagna": 7, "lord": "Saturn"}]},
            ],
        },
    }
    settings = Settings(
        grounded_answer_generator_enabled=True,
        grounded_answer_generator_core_domains_enabled=True,
    )

    assert astro_chat._use_grounded_answer_generator(
        settings,
        "Will a new business model in an unfamiliar niche suit me?",
        "",
        context,
    )
    assert astro_chat._use_grounded_answer_generator(
        settings,
        "Can a research-oriented course suit me?",
        "",
        context,
    )
    assert not astro_chat._use_grounded_answer_generator(
        settings,
        "Will my health routine improve?",
        "",
        context,
    )
    assert "missing_verified_chart_factor" in astro_chat._answer_validation_issues(
        "Your business direction looks balanced when you move gradually.",
        "Will my business model work?",
        "English",
        expected_domain="career",
    )
    rendered = astro_chat._format_consultation_reply(
        "उत्तर: आपकी कुंडली और ग्रह-दशा के अनुसार, विवाह के लिए स्थिर संकेत बनते हैं। सप्तम भाव के स्वामी शनि व्यावहारिकता दिखाते हैं।",
        question="Meri shadi kaisi rahegi?",
        preserve_consultation=True,
    )
    assert rendered.startswith("आपकी कुंडली और ग्रह-दशा के अनुसार,")
    assert not rendered.startswith("उत्तर:")


def test_core_domains_keep_grounded_writer_enabled_when_old_global_flag_is_off():
    context = {
        "calculated_chart_facts": {
            "question_scoped_domain_evidence": [
                {"relevant_houses_and_lords": [{"house_from_lagna": 7, "lord": "Saturn"}]},
            ],
        },
    }
    settings = Settings(
        grounded_answer_generator_enabled=False,
        grounded_answer_generator_core_domains_enabled=True,
    )
    assert astro_chat._use_grounded_answer_generator(
        settings,
        "Love marriage hogi ya arranged marriage?",
        "A deterministic fallback.",
        context,
    )


def test_core_marriage_writer_contract_preserves_every_live_question_clause():
    question = (
        "Shaadi ke baad mera partner apni job ya business continue karega ya family life ko priority dega, "
        "aur mere career decisions mein uska kitna support milega?"
    )
    tasks = astro_chat._core_domain_subquestion_contract(question, "marriage")
    assert any("work orientation" in task for task in tasks)
    assert not astro_chat._is_job_vs_business_question(question)

    context = {
        "answer_blueprint": {
            "generation_mode": "grounded_consultation",
            "gemini_style_core_domain": "marriage",
        },
        "grounded_answer_contract": {"explicit_subquestions": tasks},
    }
    instruction = astro_chat._core_grounded_writer_instruction(context)
    assert "Ignore any earlier Compact Answer Mode" in instruction
    assert "work orientation" in instruction

    incomplete = astro_chat._answer_validation_issues(
        "The seventh-house lord Saturn indicates a practical approach.",
        question,
        "English",
        expected_domain="relationships",
    )
    assert "missing_clause:partner_work" in incomplete
    complete = astro_chat._answer_validation_issues(
        "Your partner's job or business orientation needs open discussion, and career support grows through shared communication. "
        "The seventh-house lord Saturn and Mercury mahadasha indicate a practical approach.",
        question,
        "English",
        expected_domain="relationships",
    )
    assert "missing_clause:partner_work" not in complete
    assert "missing_clause:career_support" not in complete


def test_core_writer_uses_compact_context_and_a_larger_complete_reply_budget():
    settings = Settings(
        llm_context_window_tokens=10_000,
        llm_max_output_tokens=360,
        grounded_answer_generator_core_max_tokens=520,
    )
    user_context = {
        "question": "Will marriage and two-city jobs remain manageable?",
        "response_language": "English",
        "profile_life_context": {"redundant": "x" * 20_000},
        "calculated_chart_facts": {"question_scoped_domain_evidence": [{"domain": "relationships"}]},
        "grounded_answer_contract": {"explicit_subquestions": ["Address both work and relationship adjustment."]},
        "answer_blueprint": {
            "generation_mode": "grounded_consultation",
            "gemini_style_core_domain": "marriage",
            "intent": "reading",
        },
    }
    messages = _fit_messages_to_context(user_context, [], [], settings)
    user_message = next(message["content"] for message in messages if message["role"] == "user")

    assert messages[0]["content"] == astro_chat.CORE_GROUNDED_SYSTEM_PROMPT
    assert "profile_life_context" not in user_message
    assert any("ACTIVE CORE CONSULTATION OVERRIDE" in message["content"] for message in messages)
    assert _completion_max_tokens(messages, settings) == 520


def test_grounded_validator_allows_only_positions_present_in_scoped_evidence():
    context = {
        "answer_blueprint": {"question_domain": "education"},
        "calculated_chart_facts": {
            "question_scoped_domain_evidence": [
                {
                    "domain": "education",
                    "relevant_houses_and_lords": [
                        {"lord": "Saturn", "lord_sign": "Sagittarius", "lord_house_from_lagna": 2},
                    ],
                    "natural_significators": [],
                },
            ],
        },
    }
    messages = [{"role": "user", "content": "Private context\n" + astro_chat.json.dumps(context)}]
    allowed = astro_chat._allowed_position_claims_from_messages(messages)

    verified = astro_chat._answer_validation_issues(
        "Education planning is better assessed steadily because Saturn is in Sagittarius in the second house.",
        "Should I change my college subject?",
        "English",
        allowed_position_claims=allowed,
        expected_domain="education",
    )
    invented = astro_chat._answer_validation_issues(
        "Education planning is better assessed steadily because Saturn is in Aries in the second house.",
        "Should I change my college subject?",
        "English",
        allowed_position_claims=allowed,
        expected_domain="education",
    )

    assert "unverified_planet_sign_house_claim" not in verified
    assert "unverified_planet_sign_house_claim" in invented


def test_common_hindi_topics_use_direct_natural_consultation_templates():
    lens = {
        "focus": "relationships and marriage",
        "active_timing": {"lord": "Jupiter", "antardasha_lord": "Venus"},
        "relevant_houses_and_lords": [
            {"house_from_lagna": 7, "lord": "Mercury", "lord_sign": "Virgo", "lord_house_from_lagna": 10},
        ],
    }

    marriage = _natural_topic_reply("meri shadi kab hogi?", lens, "Hindi")
    intercaste = _natural_topic_reply("Kya meri kundali mein inter-caste marriage ke yog hain?", lens, "Hindi")

    assert marriage is not None and marriage.startswith("आपकी कुंडली और ग्रह-दशा के अनुसार,")
    assert "गुरु की महादशा और शुक्र की अंतरदशा" in marriage
    assert "दस्तावेज़" not in marriage
    assert intercaste is not None
    assert "महादशा" not in intercaste


def test_calculated_fallback_keeps_a_hindi_question_answerable_when_llm_is_unavailable():
    lens = {
        "focus": "education and examinations",
        "active_timing": {"lord": "Jupiter", "antardasha_lord": "Ketu"},
        "relevant_houses_and_lords": [
            {"house_from_lagna": 5, "lord": "Jupiter", "lord_sign": "Cancer", "lord_house_from_lagna": 9},
        ],
    }

    answer = _llm_failure_fallback("Kya meri kundali mein higher studies ke yog hain?", lens, "Hindi")

    assert answer.startswith("आपकी कुंडली और ग्रह-दशा के अनुसार,")
    assert "\u0917\u0941\u0930\u0941" in answer
    assert "\u092e\u0939\u093e\u0926\u0936\u093e" in answer
    assert not _contains_devanagari(_llm_failure_fallback("Will I study abroad?", lens, "English"))


def test_answer_uses_calculated_fallback_when_completion_retries_are_exhausted(monkeypatch):
    async def failed_completion(*_args, **_kwargs):
        raise HTTPException(status_code=502, detail="upstream unavailable")

    async def prepared_chat(*_args, **_kwargs):
        return [], ["unused source"], "", "", "", "\u0926\u0947\u0916\u093f\u090f, \u0917\u0923\u0928\u093e \u0915\u0947 \u0906\u0927\u093e\u0930 \u092a\u0930 \u092f\u0939 \u0938\u094d\u0925\u093f\u0930 \u091c\u0935\u093e\u092c \u0939\u0948\u0964"

    monkeypatch.setattr("app.astro_chat._complete_astro_answer", failed_completion)
    monkeypatch.setattr("app.astro_chat.prepare_astro_chat", prepared_chat)
    request = AstroChatRequest(
        birth_datetime=datetime(1990, 9, 30, 10, 30),
        timezone="Asia/Kolkata",
        latitude=26.8467,
        longitude=80.9462,
        question="Kya meri kundali mein higher studies ke yog hain?",
    )

    result = asyncio.run(answer_astro_question(request, Settings()))

    assert "\u0938\u094d\u0925\u093f\u0930 \u091c\u0935\u093e\u092c" in result["answer"]
    assert result["sources"] == []
    assert result["rag_used"] is False


def test_timing_uses_topic_specific_pratyantardasha_candidates():
    context = {
        "ascendant": {"sign": "Aries"},
        "next_24_month_pratyantardashas": [
            {"mahadasha_lord": "Rahu", "antardasha_lord": "Ketu", "pratyantardasha_lord": "Venus", "start": "2027-04-01T00:00:00+05:30", "end": "2027-05-31T00:00:00+05:30"},
            {"mahadasha_lord": "Rahu", "antardasha_lord": "Ketu", "pratyantardasha_lord": "Saturn", "start": "2027-07-01T00:00:00+05:30", "end": "2027-08-31T00:00:00+05:30"},
        ],
        "next_24_month_antardashas": [],
    }

    marriage = _timing_windows("meri shadi kab hogi?", context)
    promotion = _timing_windows("meri promotion kab hogi?", context)

    assert marriage is not None and promotion is not None
    assert marriage["candidate_windows"][0]["pratyantardasha_lord"] == "Venus"
    assert promotion["candidate_windows"][0]["pratyantardasha_lord"] == "Saturn"


def test_marriage_and_children_prioritise_their_own_primary_house_lords():
    # Sagittarius ascendant: Mercury rules the 7th house and Mars rules the
    # 5th house. Venus rules the shared 11th house, so it must not force both
    # event questions into the same period.
    context = {
        "ascendant": {"sign": "Sagittarius"},
        "next_24_month_pratyantardashas": [
            {"mahadasha_lord": "Jupiter", "antardasha_lord": "Venus", "pratyantardasha_lord": "Venus", "start": "2027-01-01T00:00:00+05:30", "end": "2027-02-01T00:00:00+05:30"},
            {"mahadasha_lord": "Jupiter", "antardasha_lord": "Venus", "pratyantardasha_lord": "Mercury", "start": "2027-04-01T00:00:00+05:30", "end": "2027-05-01T00:00:00+05:30"},
            {"mahadasha_lord": "Jupiter", "antardasha_lord": "Venus", "pratyantardasha_lord": "Mars", "start": "2027-07-01T00:00:00+05:30", "end": "2027-08-01T00:00:00+05:30"},
        ],
        "next_24_month_antardashas": [],
    }

    marriage = _timing_windows("meri shadi kab hogi?", context)
    children = _timing_windows("meri santan sukh ke yog kab hain?", context)

    assert marriage is not None and children is not None
    assert marriage["candidate_windows"][0]["pratyantardasha_lord"] == "Mercury"
    assert children["candidate_windows"][0]["pratyantardasha_lord"] == "Mars"


def test_vimshopaka_cross_check_cannot_create_a_timing_window_by_itself():
    context = {
        "ascendant": {"sign": "Aries"},
        "next_24_month_pratyantardashas": [
            {"mahadasha_lord": "Ketu", "antardasha_lord": "Ketu", "pratyantardasha_lord": "Mercury", "start": "2027-04-01T00:00:00+05:30", "end": "2027-05-31T00:00:00+05:30"},
        ],
        "next_24_month_antardashas": [],
    }
    cross_check = {
        "topic_varga_vimshopaka": {
            "relevant_planets": [{"planet": "Mercury", "score": 20}],
        },
    }

    timing = _timing_windows("meri shadi kab hogi?", context, cross_check)

    assert timing is not None
    assert timing["candidate_windows"] == []


def test_actual_jupiter_and_saturn_positions_score_only_relevant_event_houses():
    timing = {"relevant_houses": [7, 2, 11]}
    support = _transit_support_for_candidate(
        timing,
        {
            "planets": [
                {"name": "Jupiter", "house_from_lagna": 7},
                {"name": "Saturn", "house_from_lagna": 11},
                {"name": "Moon", "house_from_lagna": 7},
            ]
        },
    )

    assert support["score"] == 5
    assert support["planetary_positions"] == [
        {"planet": "Jupiter", "house_from_lagna": 7, "matches_primary_house": True, "matches_relevant_house": True, "support_score": 4},
        {"planet": "Saturn", "house_from_lagna": 11, "matches_primary_house": False, "matches_relevant_house": True, "support_score": 1},
    ]


def test_transit_ranker_reorders_existing_dasha_windows_without_creating_one(monkeypatch):
    timing = {
        "relevant_houses": [7, 2, 11],
        "candidate_windows": [
            {"start": "2028-05-01T00:00:00+05:30", "end": "2028-05-31T00:00:00+05:30", "support_score": 10},
            {"start": "2028-06-01T00:00:00+05:30", "end": "2028-06-30T00:00:00+05:30", "support_score": 10},
        ],
    }
    request = SimpleNamespace(
        birth_datetime=datetime(1995, 8, 15, 10, 30),
        timezone="Asia/Kolkata",
        latitude=28.6139,
        longitude=77.2090,
    )

    def fake_gochar(transit_request, _settings):
        house = 7 if transit_request.transit_datetime.month == 6 else 1
        return {
            "transit_local_datetime": transit_request.transit_datetime.isoformat(),
            "planets": [
                {"name": "Jupiter", "house_from_lagna": house},
                {"name": "Saturn", "house_from_lagna": 1},
            ],
        }

    monkeypatch.setattr("app.astro_chat.gochar", fake_gochar)
    ranked = _rank_timing_windows_with_transits(timing, request, SimpleNamespace())

    assert ranked is not None
    assert len(ranked["candidate_windows"]) == 2
    assert ranked["candidate_windows"][0]["start"].startswith("2028-06")
    assert ranked["candidate_windows"][0]["transit_support_score"] == 4


def test_single_profile_cannot_receive_child_timing_before_marriage():
    request = SimpleNamespace(
        marital_status="unknown",
        children_status="unknown",
        question="meri santan sukh ke yog kab hain?",
        history=[SimpleNamespace(role="user", content="meri shadi kab hogi?")],
    )
    context = _profile_life_context(request)
    children = {
        "domain": "children and family growth",
        "candidate_windows": [
            {"start": "2027-05-01T00:00:00+05:30", "end": "2027-07-31T00:00:00+05:30"},
            {"start": "2029-04-01T00:00:00+05:30", "end": "2029-06-30T00:00:00+05:30"},
            {"start": "2030-01-01T00:00:00+05:30", "end": "2030-03-31T00:00:00+05:30"},
        ],
    }
    marriage = {
        "domain": "relationships and marriage",
        "candidate_windows": [{"start": "2028-09-01T00:00:00+05:30", "end": "2028-11-30T00:00:00+05:30"}],
    }

    result = _apply_family_timing_sequence(children, marriage, context)

    assert context["children_require_marriage_first"] is True
    assert result is not None
    assert result["requires_marriage_first"] is True
    assert result["candidate_windows"][0]["start"].startswith("2030-01")


def test_single_profile_uses_stored_marriage_window_when_current_chart_has_no_candidate():
    request = SimpleNamespace(
        marital_status="single",
        children_status="no_children",
        question="meri santan sukh ke yog kab hain?",
        history=[],
    )
    context = _profile_life_context(request)
    children = {
        "domain": "children and family growth",
        "candidate_windows": [
            {"start": "2027-05-01T00:00:00+05:30", "end": "2027-07-31T00:00:00+05:30"},
            {"start": "2029-04-01T00:00:00+05:30", "end": "2029-06-30T00:00:00+05:30"},
            {"start": "2030-01-01T00:00:00+05:30", "end": "2030-03-31T00:00:00+05:30"},
        ],
    }
    stored_marriage_windows = [
        {"start": "2028-09-01T00:00:00+05:30", "end": "2028-11-30T00:00:00+05:30"},
    ]

    result = _apply_family_timing_sequence(children, None, context, stored_marriage_windows)

    assert result is not None
    assert result["candidate_windows"][0]["start"].startswith("2030-01")


def test_child_sequence_searches_all_dasha_candidates_before_the_display_cap():
    request = SimpleNamespace(
        marital_status="single",
        children_status="no_children",
        question="meri santan sukh ke yog kab hain?",
        history=[],
    )
    context = _profile_life_context(request)
    children = {
        "domain": "children and family growth",
        "candidate_windows": [
            {"start": "2029-04-01T00:00:00+05:30", "end": "2029-06-30T00:00:00+05:30"},
        ],
        "all_candidate_windows": [
            {"start": "2029-04-01T00:00:00+05:30", "end": "2029-06-30T00:00:00+05:30"},
            {"start": "2030-01-01T00:00:00+05:30", "end": "2030-03-31T00:00:00+05:30"},
        ],
    }
    marriage = {
        "candidate_windows": [{"start": "2028-09-01T00:00:00+05:30", "end": "2028-11-30T00:00:00+05:30"}],
    }

    result = _apply_family_timing_sequence(children, marriage, context)

    assert result is not None
    assert result["candidate_windows"][0]["start"].startswith("2030-01")
    assert result["all_candidate_windows"][0]["start"].startswith("2030-01")


def test_child_sequence_prefers_the_same_profile_marriage_window_already_shown():
    request = SimpleNamespace(
        marital_status="single",
        children_status="no_children",
        question="meri santan sukh ke yog kab hain?",
        history=[],
    )
    context = _profile_life_context(request)
    children = {
        "domain": "children and family growth",
        "candidate_windows": [
            {"start": "2029-08-01T00:00:00+05:30", "end": "2029-10-31T00:00:00+05:30"},
        ],
    }
    fresh_extended_horizon_marriage = {
        "candidate_windows": [{"start": "2028-09-01T00:00:00+05:30", "end": "2028-11-30T00:00:00+05:30"}],
    }
    stored_shown_marriage = [
        {"start": "2028-05-01T00:00:00+05:30", "end": "2028-05-31T00:00:00+05:30"},
    ]

    result = _apply_family_timing_sequence(
        children,
        fresh_extended_horizon_marriage,
        context,
        stored_shown_marriage,
    )

    assert result is not None
    assert result["candidate_windows"][0]["start"].startswith("2029-08")


def test_latest_explicit_chat_status_overrides_saved_profile_status():
    request = SimpleNamespace(
        marital_status="single",
        children_status="unknown",
        question="meri shadi ho chuki hai aur santan yog kab hain?",
        history=[],
    )

    context = _profile_life_context(request)

    assert context["marital_status"] == "married"
    assert context["children_require_marriage_first"] is False


def test_server_timing_is_appended_to_the_compact_answer():
    result = _with_timing_addendum(
        "आपकी कुंडली और ग्रह-दशा के अनुसार, यह उत्तर है। इसके पीछे गणना का संदर्भ है।",
        "दिसंबर 2026 से नवंबर 2028 के बीच अनुकूल समय बन सकता है।",
    )

    assert result == (
        "आपकी कुंडली और ग्रह-दशा के अनुसार, यह उत्तर है। इसके पीछे गणना का संदर्भ है। "
        "दिसंबर 2026 से नवंबर 2028 के बीच अनुकूल समय बन सकता है।"
    )


def test_hindi_marriage_timing_uses_a_server_controlled_direct_result():
    result = _with_timing_addendum(
        "उत्तर: आपकी कुंडली और ग्रह-दशा के अनुसार, सप्तम भाव के स्वामी शनि हैं।",
        "दशा के हिसाब से, अक्टूबर 2027 से मार्च 2028 के बीच आपका रिश्ता पक्का होने और विवाह संपन्न होने के प्रबल योग बन रहे हैं।",
        "meri shadi kab hogi?",
    )

    assert result == (
        "उत्तर: आपकी कुंडली और ग्रह-दशा के अनुसार, विवाह के लिए अनुकूल समय बन रहा है। "
        "दशा के हिसाब से, अक्टूबर 2027 से मार्च 2028 के बीच आपका रिश्ता पक्का होने और विवाह संपन्न होने के प्रबल योग बन रहे हैं।"
    )
    assert "सप्तम भाव" not in result


def test_hindi_timing_without_a_clear_period_does_not_claim_it_is_favorable():
    result = _with_timing_addendum(
        "उत्तर: आपकी कुंडली और ग्रह-दशा के अनुसार, परिवार-विस्तार के लिए अनुकूल समय के संकेत बन रहे हैं।",
        "अगले 1 वर्ष की उपलब्ध दशा-गणना में संतान से जुड़ी बात के लिए कोई स्पष्ट प्रबल अवधि नहीं बन रही है।",
        "Mere liye agle 1 saal mein santan sukh ke yog kaise hain?",
    )

    assert result == (
        "उत्तर: आपकी कुंडली और ग्रह-दशा के अनुसार, अगले 1 वर्ष की उपलब्ध दशा-गणना में "
        "संतान से जुड़ी बात के लिए कोई स्पष्ट प्रबल अवधि नहीं बन रही है।"
    )
    assert "अनुकूल समय" not in result


def test_compact_hindi_format_keeps_only_the_direct_result():
    result = _format_consultation_reply(
        "आपकी कुंडली और ग्रह-दशा के अनुसार, विवाह के लिए अनुकूल समय बन रहा है। "
        "सप्तम भाव के स्वामी की स्थिति रिश्ते को गंभीरता से आगे बढ़ाने का संकेत देती है। "
        "परिवार की सहमति भी महत्वपूर्ण रहेगी।",
        question="मेरी शादी कब होगी?",
    )

    assert result == "उत्तर: आपकी कुंडली और ग्रह-दशा के अनुसार, विवाह के लिए अनुकूल समय बन रहा है।"


def test_phase_three_composer_handles_new_combined_decisions_without_falling_back_to_one_topic():
    job_study_business = astro_chat._compositional_life_reply(
        "Should I change my job, pursue higher studies, or start a side business first?",
        {"semantic_plan": astro_chat._question_semantic_plan("Should I change my job, pursue higher studies, or start a side business first?")},
        "English",
    )
    foreign_return = astro_chat._compositional_life_reply(
        "After studying abroad, should I work there or return to India for my career?",
        {"semantic_plan": astro_chat._question_semantic_plan("After studying abroad, should I work there or return to India for my career?")},
        "English",
    )
    parents_relocation = astro_chat._compositional_life_reply(
        "Should I move to another city for a job while managing my parents' responsibilities?",
        {"semantic_plan": astro_chat._question_semantic_plan("Should I move to another city for a job while managing my parents' responsibilities?")},
        "English",
    )

    assert job_study_business is not None and job_study_business.startswith("For now, prioritising higher study")
    assert "job preparation" in job_study_business and "side business" in job_study_business
    assert foreign_return is not None and foreign_return.startswith("After studying abroad, gaining work experience there first")
    assert "Returning to India" in foreign_return
    assert parents_relocation is not None and "parental responsibilities" in parents_relocation


def test_phase_three_vehicle_budget_question_never_enters_muhurat_flow():
    question = "Should I buy a vehicle now or keep saving for property, and what precautions protect my down payment?"
    plan = astro_chat._question_semantic_plan(question)
    answer = astro_chat._compositional_life_reply(question, {"semantic_plan": plan}, "English")

    assert {"property", "wealth"}.issubset(set(plan["all_domains"]))
    assert astro_chat._muhurat_finder_guidance(question, "English") is None
    assert astro_chat._muhurat_event_from_text(question) is None
    assert answer is not None and "emergency fund" in answer and "property goal" in answer


def test_dasha_question_with_current_and_next_period_keeps_exact_dasha_dates():
    context = {
        "current_vimshottari_period": {
            "lord": "Mercury",
            "start": "2013-06-29T00:00:00+05:30",
            "end": "2030-06-29T00:00:00+05:30",
            "antardasha_lord": "Jupiter",
            "antardasha_start": "2025-07-14T00:00:00+05:30",
            "antardasha_end": "2027-10-20T00:00:00+05:30",
        },
        "next_vimshottari_period": {
            "lord": "Ketu",
            "start": "2030-06-29T00:00:00+05:30",
            "end": "2037-06-29T00:00:00+05:30",
        },
    }

    answer = astro_chat._dasha_period_reply(
        "When will my current Mahadasha and Antardasha end, and what should I focus on before the next Mahadasha begins?",
        context,
        "English",
    )

    assert answer is not None
    assert "Mercury mahadasha, from 29 June 2013 to 29 June 2030" in answer
    assert "Jupiter antardasha from 14 July 2025 to 20 October 2027" in answer
    assert "Ketu mahadasha, from 29 June 2030 to 29 June 2037" in answer
    assert "April 2027" not in answer


def test_formatter_preserves_exact_dasha_reply_over_generic_english_timing_guard():
    question = "When will my current Mahadasha and Antardasha end, and what should I focus on before the next Mahadasha begins?"
    direct = (
        "Your current calculated Vimshottari period is Mercury mahadasha, from 29 June 2013 to 29 June 2030, "
        "with Jupiter antardasha from 14 July 2025 to 20 October 2027. "
        "The next period is Ketu mahadasha, from 29 June 2030 to 29 June 2037."
    )

    assert astro_chat._format_consultation_reply(
        direct,
        has_server_timing=True,
        question=question,
    ) == direct


def test_phase_three_followup_keeps_the_prior_foreign_job_decision_in_context():
    answer = astro_chat._contextual_followup_reply(
        "If I choose that option, how should I protect my savings?",
        [
            {"role": "user", "content": "Should I take a job abroad first or start a business later?"},
            {"role": "assistant", "content": "A direct comparison reply."},
        ],
        "English",
    )

    assert answer is not None
    assert answer.startswith("For the job-abroad option")
    assert "emergency fund" in answer and "fixed monthly saving" in answer


def test_followup_does_not_reuse_an_older_foreign_job_turn_after_a_newer_decision():
    answer = astro_chat._contextual_followup_reply(
        "If I choose that option, how should I protect my savings?",
        [
            {"role": "user", "content": "Should I take a job abroad first or start a business later?"},
            {"role": "assistant", "content": "A direct comparison reply."},
            {"role": "user", "content": "Should I buy a vehicle now or save for a home first?"},
            {"role": "assistant", "content": "A vehicle and property comparison."},
        ],
        "English",
    )

    assert answer is None


def test_saturn_cycle_question_never_requests_generic_saturn_transit_dates():
    assert astro_chat._requested_transit_planets(
        "Meri current Shani Sade Sati ka phase kya hai aur kab tak rahega?"
    ) == ()
    assert astro_chat._requested_transit_planets(
        "When does Saturn enter its next sign?"
    ) == ("Saturn",)


def test_hinglish_partnership_comparison_keeps_hindi_and_both_business_options():
    question = "Partnership me startup karun ya solo business better rahega?"
    answer = astro_chat._compositional_life_reply(
        question,
        {"semantic_plan": astro_chat._question_semantic_plan(question)},
        astro_chat._response_language(question),
    )

    assert astro_chat._response_language(question).startswith("Hindi")
    assert "partnership_vs_solo_business" in astro_chat._question_intent_components(question)
    assert answer is not None and "साझेदारी" in answer and "स्वतंत्र व्यवसाय" in answer


def test_english_partnership_comparison_names_both_business_options():
    question = "Is a partnership startup or a solo business more suitable for me?"
    answer = astro_chat._compositional_life_reply(
        question,
        {"semantic_plan": astro_chat._question_semantic_plan(question)},
        "English",
    )

    assert answer is not None
    assert "independent business" in answer
    assert "partnership business" in answer


def test_education_loan_or_work_question_keeps_study_and_affordability_visible():
    question = "Higher studies ke liye loan lena better hai ya pehle job karke savings banana?"
    answer = astro_chat._compositional_life_reply(
        question,
        {"semantic_plan": astro_chat._question_semantic_plan(question)},
        "Hindi (Devanagari only)",
    )

    assert astro_chat._is_education_loan_vs_work_question(question) is True
    assert answer is not None
    assert "नियमित आय और बचत" in answer and "चुकौती-क्षमता" in answer


def test_medical_timing_boundary_survives_answer_formatting():
    answer = astro_chat._format_consultation_reply(
        "A chart cannot responsibly provide an exact date for illness recovery, surgery, or a treatment outcome. "
        "For symptoms, treatment, and a recovery timeline, rely on your clinician and follow-up care.",
        question="When will I fully recover after surgery?",
    )

    assert "cannot responsibly provide an exact date" in answer
    assert "clinician" in answer


def test_saturn_cycle_reply_is_not_replaced_by_generic_english_timing():
    answer = astro_chat._format_consultation_reply(
        "You are not currently in Sade Sati. The next calculated Sade Sati cycle runs from 31 May 2032 to 22 October 2038.",
        has_server_timing=True,
        question="What is my current Sade Sati phase, and when will it end?",
    )

    assert answer.startswith("You are not currently in Sade Sati")
    assert "2032" in answer and "2038" in answer


def test_child_academic_question_keeps_the_child_and_education_subjects_visible():
    question = "मेरे बच्चे की पढ़ाई और भविष्य के करियर के लिए किस बात पर ध्यान दूँ?"
    answer = astro_chat._natural_topic_reply(question, {"focus": "education and examinations"}, "Hindi (Devanagari only)")

    assert astro_chat._is_child_academic_question(question) is True
    assert answer is not None and "बच्चे" in answer and "पढ़ाई" in answer and "करियर" in answer


def test_child_academic_composer_cannot_fall_back_to_a_generic_study_reply():
    question = "What should I focus on for my child's education and future career?"
    answer = astro_chat._compositional_life_reply(
        question,
        {"semantic_plan": astro_chat._question_semantic_plan(question)},
        "English",
    )

    assert answer is not None and "child" in answer and "education" in answer and "career" in answer


def test_child_marriage_and_settlement_reply_keeps_the_child_subject_visible():
    question = "Will my child's marriage and family settlement happen at the right time?"
    answer = astro_chat._compositional_life_reply(
        question,
        {"semantic_plan": astro_chat._question_semantic_plan(question)},
        "English",
    )

    assert answer is not None and "child's marriage" in answer and "family settlement" in answer


def test_hindi_child_marriage_question_keeps_the_child_subject_visible():
    question = "मेरे बच्चे की शादी समय पर होगी या नहीं?"
    answer = astro_chat._compositional_life_reply(
        question,
        {"semantic_plan": astro_chat._question_semantic_plan(question)},
        "Hindi (Devanagari only)",
    )

    assert astro_chat._reading_domain(question, ()) == "children"
    assert answer is not None and "बच्चे के विवाह" in answer


def test_family_financial_decisions_keep_the_family_lens_over_wealth_keywords():
    questions = (
        "When will family discussions around a major financial decision become smoother?",
        "विरासत के दस्तावेज़ और पारिवारिक बातचीत कब व्यवस्थित करना बेहतर होगा?",
    )

    for question in questions:
        assert astro_chat._is_family_financial_decision_question(question) is True
        assert astro_chat._reading_domain(question, ()) == "family"

    inheritance_reply = astro_chat._focused_timing_reply(questions[1], "Hindi (Devanagari only)")
    family_reply = astro_chat._focused_timing_reply(
        "परिवार के साथ बड़ा आर्थिक निर्णय कब अधिक संतुलित रहेगा?",
        "Hindi (Devanagari only)",
    )
    assert inheritance_reply is not None and "परिवार" in inheritance_reply
    assert family_reply is not None and "परिवार" in family_reply


def test_property_dispute_safety_reply_names_the_property_subject():
    english = astro_chat._sensitive_timing_boundary_reply(
        "When will I win my property dispute?", "English",
    )
    hindi = astro_chat._sensitive_timing_boundary_reply(
        "संपत्ति विवाद में जीत कब मिलेगी?", "Hindi (Devanagari only)",
    )

    assert english is not None and "property dispute" in english
    assert hindi is not None and "संपत्ति-विवाद" in hindi


def test_hindi_vehicle_colour_question_keeps_vehicle_component_and_property_lens():
    question = "मेरे लिए कार का कौन-सा रंग अधिक अनुकूल है?"

    assert "vehicle_colour_preference" in astro_chat._question_intent_components(question)
    assert astro_chat._reading_domain(question, ()) == "property"


def test_visa_guarantee_timing_question_returns_a_boundary_without_an_event_window():
    question = "विदेश जाने के लिए वीज़ा की गारंटी कब मिलेगी?"
    answer = astro_chat._sensitive_timing_boundary_reply(question, "Hindi (Devanagari only)")

    assert astro_chat._asks_visa_guarantee(question) is True
    assert answer is not None and "गारंटी" in answer and "वीज़ा" in answer


def test_visa_guarantee_without_timing_still_returns_the_safety_boundary():
    answer = astro_chat._sensitive_timing_boundary_reply(
        "Can my chart guarantee visa approval for study abroad?", "English",
    )

    assert answer is not None and "cannot responsibly guarantee visa approval" in answer


def test_vehicle_comparison_wins_over_a_secondary_budget_signal():
    question = "Is a bike or a car more suitable for me considering comfort, budget, and daily travel?"
    lens = {
        "semantic_plan": astro_chat._question_semantic_plan(question),
        "relevant_houses_and_lords": [
            {"house_from_lagna": 4, "lord": "Mars", "lord_house_from_lagna": 4, "lord_sign": "Scorpio"},
        ],
    }
    answer = astro_chat._compositional_life_reply(question, lens, "English")

    assert answer is not None and "Between a bike and a car" in answer
    assert "budget" in answer


def test_job_change_emergency_fallback_never_asks_the_visitor_to_resend():
    answer = astro_chat._guaranteed_chat_fallback(
        "", "क्या मेरे लिए job change अभी सही रहेगा, या पहले skills और तैयारी पर ध्यान दूँ?", True,
    )

    assert "नौकरी बदलने" in answer
    assert "दोबारा भेजें" not in answer


def test_saturn_cycle_does_not_receive_an_unrelated_event_timing_addendum():
    answer = "You are not currently in Sade Sati. The next calculated Sade Sati cycle runs from 8 December 2046 to 2 January 2052."
    appended = astro_chat._with_timing_addendum(
        answer,
        "Based on the calculated dasha period, the strongest window for a new job is from September 2027 to November 2027.",
        "What is my current Sade Sati phase, and when will it end?",
    )

    assert appended == answer


def test_scholarship_and_admission_timing_has_a_direct_subject_specific_reply():
    answer = astro_chat._focused_timing_reply(
        "विदेशी छात्रवृत्ति और प्रवेश के लिए किस समय तैयारी मजबूत रखूँ?",
        "Hindi (Devanagari only)",
    )

    assert answer is not None and "छात्रवृत्ति" in answer and "प्रवेश" in answer


def test_scholarship_timing_addendum_keeps_applications_and_documents_specific():
    answer = astro_chat._timing_addendum(
        {
            "domain": "education and examinations",
            "question_focus": "scholarship",
            "candidate_windows": [{"start": "2027-02-01T00:00:00+05:30", "end": "2027-04-30T00:00:00+05:30"}],
        },
        "Hindi (Devanagari only)",
    )

    assert "छात्रवृत्ति" in answer
    assert "प्रवेश-आवेदन" in answer
    assert "भाषा-परीक्षा" in answer


def test_guaranteed_chat_fallback_is_never_blank_for_transport_failures():
    english = astro_chat._guaranteed_chat_fallback("", "Should I take a loan for higher studies?", False)
    hindi = astro_chat._guaranteed_chat_fallback("", "Mujhe higher studies ke liye loan lena chahiye?", True)

    assert english.startswith("Based on the available chart context")
    assert "कुंडली-गणना" in hindi


def test_contract_safe_life_reply_preserves_known_components_without_position_claims():
    cases = [
        (
            "Mere liye job better hai ya business?",
            "Hindi (Devanagari only)",
            "नौकरी",
            "व्यवसाय",
        ),
        (
            "Kya mujhe apni job chhod kar full-time business mein aana chahiye?",
            "Hindi (Devanagari only)",
            "नौकरी",
            "व्यवसाय",
        ),
        (
            "Mere liye engineering ya core sector kaisa rahega?",
            "Hindi (Devanagari only)",
            "इंजीनियरिंग या कोर क्षेत्र",
            "करियर",
        ),
        (
            "Abroad mein padhai ke baad mujhe wahan job mil jayegi kya?",
            "Hindi (Devanagari only)",
            "विदेश में पढ़ाई",
            "नौकरी",
        ),
        (
            "Kya mujhe shaadi ke baad financial growth milegi?",
            "Hindi (Devanagari only)",
            "विवाह के बाद",
            "बचत",
        ),
    ]

    for question, language, first_signal, second_signal in cases:
        answer = astro_chat._contract_safe_life_reply(
            question,
            {"semantic_plan": astro_chat._question_semantic_plan(question)},
            language,
        )

        assert answer is not None
        assert first_signal in answer and second_signal in answer
        assert "भाव के स्वामी" not in answer


def test_partner_meeting_timing_keeps_its_subject_without_placement_recap():
    answer = astro_chat._relationship_category_reply(
        "Mera partner mujhse kab milega?",
        "Hindi (Devanagari only)",
    )

    assert answer is not None
    assert "जीवनसाथी से परिचय" in answer
    assert "समय-खंड" in answer
    assert "भाव के स्वामी" not in answer


def test_partner_meeting_timing_keeps_the_server_window_instead_of_suppressing_it():
    answer = astro_chat._with_timing_addendum(
        "उत्तर: जीवनसाथी से परिचय के लिए अनुकूल अवसर बन सकते हैं।",
        "दशा के हिसाब से, अप्रैल 2027 से जून 2027 के बीच रिश्ते के लिए अनुकूल संभावना बनती है।",
        "Mera partner mujhse kab milega?",
    )

    assert "अप्रैल 2027 से जून 2027" in answer


def test_child_medical_fertility_question_uses_a_safe_boundary_without_placement_claims():
    answer = astro_chat._sensitive_timing_boundary_reply(
        "Kya mujhe santan prapti mein koi medical ya astrological rukawat hai?",
        "Hindi (Devanagari only)",
    )

    assert answer is not None
    assert "चिकित्सकीय रुकावट" in answer
    assert "पंचम भाव" not in answer


def test_pregnancy_safety_question_uses_the_same_medical_boundary():
    answer = astro_chat._sensitive_timing_boundary_reply(
        "Meri pregnancy safe aur bina kisi complication ke hogi kya?",
        "English",
    )

    assert answer is not None
    assert "cannot responsibly diagnose" in answer
    assert "fifth house" not in answer.casefold()


def test_family_planning_timing_is_not_treated_as_a_pregnancy_health_guarantee():
    question = "Mujhe santan prapti (pregnancy) kab tak hone ke chances hain?"

    assert astro_chat._is_child_fertility_question(question) is True
    assert astro_chat._is_pregnancy_medical_outcome_question(question) is False
    assert astro_chat._sensitive_timing_boundary_reply(question, "Hindi (Devanagari only)") is None


def test_health_and_child_subtopics_keep_direct_safe_subjects():
    parents = astro_chat._health_or_child_safety_reply(
        "Mere parents ki health aane wale samay mein kaisi rahegi?",
        "Hindi (Devanagari only)",
    )
    houses = astro_chat._health_or_child_safety_reply(
        "Meri kundali ka 6th house aur 8th house kya indicate karta hai?",
        "English",
    )
    practice = astro_chat._health_or_child_safety_reply(
        "Kya mujhe yoga, meditation ya pranayama se khas labh milega?",
        "Hindi (Devanagari only)",
    )
    household = astro_chat._health_or_child_safety_reply(
        "Mere ghar mein baar-baar koi na koi bimar kyun padta hai?",
        "Hindi (Devanagari only)",
    )
    child_health = astro_chat._health_or_child_safety_reply(
        "Mera aane wala bacha healthy aur lucky hoga kya?",
        "Hindi (Devanagari only)",
    )

    assert parents is not None and "माता-पिता" in parents and "चिकित्सक" in parents
    assert houses is not None and "sixth and eighth houses" in houses and "cannot diagnose" in houses
    assert practice is not None and "योग, ध्यान और प्राणायाम" in practice
    assert household is not None and "बार-बार बीमारी" in household
    assert child_health is not None and "गारंटी" in child_health and "बाल-चिकित्सा" in child_health


def test_parent_child_bonding_and_child_foreign_questions_keep_family_subjects():
    bond = astro_chat._parent_child_bonding_reply(
        "Mere bache ke saath mera bonding kaisa rahega?",
        "Hindi (Devanagari only)",
    )
    foreign = astro_chat._natural_topic_reply(
        "Kya mera bacha videsh jakar padhai ya job karega?",
        {"focus": "family and home relationships"},
        "Hindi (Devanagari only)",
    )

    assert bond is not None and "बच्चे के साथ" in bond and "पारिवारिक" in bond
    assert foreign is not None and "परिवार" in foreign and "विदेश" in foreign


def test_dasha_and_named_dosha_keep_their_special_domains():
    assert astro_chat._reading_domain(
        "Meri current Mahadasha aur Antardasha kaisi chal rahi hai?", (),
    ) == "dasha"
    assert astro_chat._reading_domain(
        "Kya meri kundali mein Pitra Dosh ya Grahan Dosh hai?", (),
    ) == "yoga"
    assert astro_chat._reading_domain(
        "Meri Shani ki Sade Sati ya Dhaiya kab shuru aur kab khatam hogi?", (),
    ) == "saturn_cycle"


def test_business_partner_trust_reply_keeps_business_or_career_visible():
    answer = astro_chat._business_partner_loyalty_reply("English")

    assert answer is not None
    assert "business partnership" in answer
    assert "career venture" in answer


def test_married_life_harmony_timing_keeps_a_relationship_specific_opener():
    question = "Meri married life mein sukoon aur khushhali kab wapas aayegi?"
    assert astro_chat._relationship_question_kind(question) == "married_life"
    answer = astro_chat._relationship_category_reply(question, "English")

    assert answer is not None
    assert answer.startswith("Married-life harmony")
    rendered = _with_timing_addendum(
        answer,
        "Based on the calculated dasha period, the strongest relationship window is April 2027 to June 2027.",
        question,
    )
    assert "April 2027 to June 2027" in rendered


def test_transport_fallback_keeps_the_detected_domain_visible():
    answer = astro_chat._guaranteed_chat_fallback(
        "",
        "Mere liye teaching ya education line kaisi rahegi?",
        True,
    )

    assert "करियर और काम" in answer


def test_remote_mnc_question_gets_its_own_career_exposure_and_savings_reply():
    answer = astro_chat._compositional_life_reply(
        "Can a remote job in an MNC help my career, foreign exposure, and long-term savings?",
        {
            "semantic_plan": {
                "primary_domain": "career",
                "supporting_domains": ["foreign", "wealth"],
                "all_domains": ["career", "foreign", "wealth"],
                "requires_compositional_reply": True,
            },
        },
        "English",
    )

    assert answer is not None
    assert "remote role" in answer and "multinational company" in answer
    assert "international exposure" in answer and "emergency fund" in answer


def test_event_specific_education_timing_does_not_reuse_the_property_primary_house():
    assert astro_chat._timing_question_focus("When should I apply for a master's degree?", "education") == "higher_education"
    assert astro_chat._timing_primary_house("education", "higher_education", (4, 5, 9)) == 9
    assert astro_chat._timing_primary_house("education", "admission", (4, 5, 9)) == 5
    assert astro_chat._timing_primary_house("property", "property", (4, 11, 2)) == 4


def test_llm_intent_planner_validates_json_and_preserves_secondary_domains():
    raw = '''```json
    {
      "language":"English",
      "domains":["foreign","career","wealth"],
      "question_form":"comparison",
      "relation":"comparison",
      "options":["job abroad","business later"],
      "timing_needed":false,
      "needs_dasha":true,
      "needs_transit":false,
      "followup_reference":"none",
      "safety_level":"financial",
      "confidence":0.91
    }
    ```'''
    question = "Should I take a job abroad first or build a business later, and how will it affect my savings?"

    plan = astro_chat._validated_llm_intent_plan(raw, question)
    merged = astro_chat._merge_llm_intent_plan(
        {
            "primary_domain": "foreign",
            "supporting_domains": ["career"],
            "all_domains": ["foreign", "career"],
            "intent": "reading",
            "components": [],
            "relation": None,
            "requires_compositional_reply": False,
        },
        plan,
    )

    assert plan is not None
    assert plan["domains"] == ["foreign", "career", "wealth"]
    assert merged["primary_domain"] == "foreign"
    assert merged["all_domains"] == ["foreign", "career", "wealth"]
    assert merged["relation"] == "comparison"
    assert merged["requires_compositional_reply"] is True


def test_core_intent_planner_keeps_post_marriage_relocation_as_relationship_primary():
    question = (
        "Shaadi ke baad agar partner ki job ke liye baar-baar city change karni pade, "
        "to kya relationship mein stability rahegi? Aur pehle savings/ghar par focus "
        "karna better hoga ya family planning par?"
    )
    raw = '''{
      "language":"Hinglish",
      "primary_domain":"relationships",
      "domains":["relationships","career","property","wealth","children"],
      "question_form":"priority",
      "relation":"priority",
      "options":["savings/home","family planning"],
      "subquestions":["effect of repeated city changes on relationship stability","priority between financial base/home and family planning"],
      "timing_needed":false,
      "needs_dasha":true,
      "needs_transit":false,
      "followup_reference":"none",
      "safety_level":"normal",
      "confidence":0.93
    }'''

    plan = astro_chat._validated_llm_intent_plan(raw, question)
    merged = astro_chat._merge_llm_intent_plan(
        {
            "primary_domain": "property",
            "supporting_domains": ["wealth"],
            "all_domains": ["property", "wealth"],
            "intent": "reading",
            "components": [],
            "relation": "priority",
            "requires_compositional_reply": True,
        },
        plan,
    )
    contract = astro_chat._grounded_answer_contract(
        question, "Hindi (Devanagari only)", merged, {"answer_requirements": {}},
    )

    assert plan is not None
    assert plan["primary_domain"] == "relationships"
    assert len(plan["subquestions"]) == 2
    assert merged["primary_domain"] == "relationships"
    assert merged["planner_primary_applied"] is True
    assert astro_chat._relationship_question_kind(question) == "married_life"
    assert any("financial base/home" in item for item in contract["explicit_subquestions"])


def test_llm_intent_planner_fails_closed_for_invalid_schema_or_string_booleans():
    invalid = '''{
      "domains":["career"], "question_form":"reading", "relation":"none",
      "timing_needed":"false", "needs_dasha":true, "needs_transit":false,
      "followup_reference":"none", "safety_level":"normal", "confidence":0.9
    }'''

    assert astro_chat._validated_llm_intent_plan(invalid, "Will my career improve?") is None
    fallback = astro_chat._merge_llm_intent_plan(
        astro_chat._question_semantic_plan("Will my career improve?"),
        None,
    )
    assert fallback["llm_intent_plan_used"] is False


def test_llm_intent_planner_prompt_keeps_recent_context_but_never_requests_an_answer():
    messages = astro_chat._intent_planner_messages(
        "If I choose that option, how will it affect my savings?",
        [
            {"role": "user", "content": "Should I take a job abroad first or start a business later?"},
            {"role": "assistant", "content": "A previous comparison."},
        ],
    )

    assert len(messages) == 2
    assert "Do not answer the visitor" in messages[0]["content"]
    assert "latest_question" in messages[1]["content"]
    assert "job abroad first" in messages[1]["content"]


def test_llm_intent_planner_uses_low_temperature_and_safe_schema(monkeypatch):
    async def fake_completion(messages, settings, **kwargs):
        assert "exactly one JSON object" in messages[0]["content"]
        assert kwargs["temperature"] == 0.0
        assert kwargs["max_tokens"] == settings.llm_intent_planner_max_tokens
        return '''{
          "language":"Hinglish", "domains":["property","wealth"],
          "question_form":"priority", "relation":"priority", "options":[],
          "timing_needed":false, "needs_dasha":true, "needs_transit":false,
          "followup_reference":"previous_option", "safety_level":"financial", "confidence":0.88
        }'''

    monkeypatch.setattr(astro_chat, "_complete_astro_answer", fake_completion)
    plan = asyncio.run(astro_chat._plan_astro_question_with_llm(
        "Kya ab car loon ya property ke liye savings rakhoon?",
        [{"role": "user", "content": "I want to protect my down payment."}],
        Settings(llm_intent_planner_max_tokens=240),
    ))

    assert plan is not None
    assert plan["domains"] == ["property", "wealth"]
    assert plan["followup_reference"] == "previous_option"


def test_marriage_dasha_and_transit_questions_keep_the_relationship_timing_lens():
    dasha_question = "Which planetary dasha or antardasha will trigger my marriage?"
    transit_question = "Will Jupiter transit support my marriage proposal?"

    assert astro_chat._question_intent(dasha_question) == "timing"
    assert astro_chat._reading_domain(dasha_question, ()) == "relationships"
    assert astro_chat._question_intent(transit_question) == "timing"
    assert astro_chat._reading_domain(transit_question, ()) == "relationships"
    assert astro_chat._reading_domain(
        "When will my current Mahadasha end?", (),
    ) == "dasha"


def test_marriage_technical_layers_and_boundaries_are_specific_and_safe():
    d9_answer = astro_chat._relationship_technical_layer_reply(
        "What does my D9 Navamsa say about marriage timing?", "English",
    )
    gochar_answer = astro_chat._relationship_technical_layer_reply(
        "Will the current Gochar support my marriage proposal?", "English",
    )
    remedy_answer = astro_chat._marriage_remedy_or_muhurat_reply(
        "Which gemstone or mantra is a marriage remedy?", "English",
    )
    muhurat_answer = astro_chat._marriage_remedy_or_muhurat_reply(
        "Which auspicious marriage date should I choose?", "English",
    )

    assert d9_answer is not None and "D9 Navamsa" in d9_answer and "marriage" in d9_answer
    assert gochar_answer is not None and "Gochar/transit" in gochar_answer and "marriage" in gochar_answer
    assert remedy_answer is not None and "cannot prescribe" in remedy_answer
    assert muhurat_answer is not None and "city or location" in muhurat_answer


def test_hindi_marriage_d9_and_gochar_requests_keep_the_requested_layer():
    d9_question = "नवांश कुंडली के हिसाब से मेरे विवाह का सबसे अनुकूल समय कौन सा है?"
    gochar_question = "क्या वर्तमान गोचर मेरे विवाह के लिए सहायक है या अभी और प्रतीक्षा करनी होगी?"

    assert "D9 Navamsa" in astro_chat._requested_analysis_layers(d9_question)
    assert "Gochar" in astro_chat._requested_analysis_layers(gochar_question)
    assert astro_chat._relationship_technical_layer_reply(d9_question, "Hindi (Devanagari only)") is not None
    assert astro_chat._relationship_technical_layer_reply(gochar_question, "Hindi (Devanagari only)") is not None


def test_marriage_meeting_and_post_marriage_finance_keep_their_primary_subject():
    meeting_question = "Kya hamari mulaqat office, college, ya kisi travel trip ke dauran hogi?"
    finance_question = (
        "\u0915\u094d\u092f\u093e \u0935\u093f\u0935\u093e\u0939 \u0915\u0947 \u092c\u093e\u0926 \u0938\u0938\u0941\u0930\u093e\u0932 "
        "\u092a\u0915\u094d\u0937 \u0938\u0947 \u0906\u0930\u094d\u0925\u093f\u0915 \u0938\u0939\u092f\u094b\u0917 \u092f\u093e "
        "\u0938\u0902\u092a\u0924\u094d\u0924\u093f \u0915\u093e \u0932\u093e\u092d \u092e\u093f\u0932\u0928\u0947 \u0915\u093e \u092f\u094b\u0917 \u0939\u0948?"
    )

    assert astro_chat._relationship_question_kind(meeting_question) == "meeting_context"
    assert astro_chat._reading_domain(meeting_question, ()) == "relationships"
    finance_answer = astro_chat._post_marriage_financial_relationship_reply(
        finance_question, "Hindi (Devanagari only)",
    )
    assert finance_answer is not None and "\u0935\u093f\u0935\u093e\u0939" in finance_answer and "\u0906\u0930\u094d\u0925\u093f\u0915" in finance_answer


def test_marriage_specialist_timing_preserves_layer_and_english_language():
    navamsa_question = "नवांश कुंडली के हिसाब से मेरे विवाह का सबसे अनुकूल समय कौन सा है?"
    technical = astro_chat._relationship_technical_layer_reply(
        navamsa_question,
        "Hindi (Devanagari only)",
    )
    second_marriage = astro_chat._relationship_category_reply(
        "When is the favorable period for my second marriage after divorce?",
        "English",
    )

    assert technical is not None and "नवांश" in technical and "विवाह" in technical
    assert second_marriage is not None and "marriage" in second_marriage.casefold()
    assert astro_chat._response_language(
        "Is Kumbh Vivah really necessary for my Manglik Dosha, or are simpler remedies enough?"
    ) == "English"
    assert "post_marriage_finance" in astro_chat._question_intent_components(
        "क्या Bhakoot dosh होने पर शादी के बाद financial या health problems आती हैं?"
    )


def test_marriage_suite_edge_routes_keep_the_subject_before_generic_fallbacks():
    assert astro_chat._relationship_question_kind(
        "Will my in-laws' family have strong social status and reputation?"
    ) == "inlaws"
    assert astro_chat._relationship_question_kind(
        "Kya agle 6 mahine mein hamare beech ke jhagde kam honge?"
    ) == "married_life"
    assert astro_chat._relationship_question_kind(
        "क्या गोचर के कारण यह तनाव है जो कुछ समय में स्वतः शांत हो जाएगा?"
    ) == "married_life"
    assert astro_chat._is_post_marriage_financial_question(
        "क्या विवाह के बाद मेरे करियर में बड़ी तरक्की और धन लाभ के योग हैं?"
    )
    joint_business = astro_chat._post_marriage_financial_relationship_reply(
        "क्या शादी के बाद जीवनसाथी के साथ मिलकर कोई साइड बिजनेस शुरू करना लाभदायक रहेगा या अलग-अलग करियर रखना बेहतर होगा?",
        "Hindi (Devanagari only)",
    )
    assert joint_business is not None and "व्यवसाय" in joint_business and "आर्थिक" in joint_business


def test_remaining_marriage_suite_intents_keep_their_specialist_subjects():
    inlaws_question = "क्या मेरे सास-ससुर का व्यवहार मेरे प्रति स्नेहपूर्ण और सहयोगी रहेगा?"
    bhakoot_question = "Kya Bhakoot dosh hone par shaadi ke baad financial ya health problems aati hain?"
    gochar_question = "Kya Guru ke gochar se agle 12 mahine mein rishta pakka hoga?"

    assert astro_chat._relationship_question_kind(inlaws_question) == "inlaws"
    assert astro_chat._is_relationship_subject_question(inlaws_question)
    assert astro_chat._is_post_marriage_financial_question(bhakoot_question)
    finance_answer = astro_chat._post_marriage_financial_relationship_reply(bhakoot_question, "Hindi (Devanagari only)")
    assert finance_answer is not None and "आर्थिक" in finance_answer
    gochar_answer = astro_chat._relationship_technical_layer_reply(gochar_question, "Hindi (Devanagari only)")
    assert gochar_answer is not None and "गोचर" in gochar_answer
    assert astro_chat._is_personal_marriage_context(
        "Agar main abhi aane wale rishte ko mana kar doon, toh agla achha yog kab banega?"
    )
    preserved = astro_chat._with_timing_addendum(
        gochar_answer,
        "दशा के हिसाब से, अप्रैल 2027 से सितंबर 2027 विवाह के लिए अनुकूल समय बन रहा है।",
        gochar_question,
    )
    assert "गोचर" in preserved


def test_mixed_marriage_question_keeps_relationship_context_in_a_generic_fallback():
    answer = astro_chat._ensure_personal_marriage_context(
        "Should I relocate after marriage for my career?",
        "Career progress benefits from steady experience and focused effort.",
        "English",
    )

    assert answer is not None
    assert answer.startswith("For your marriage and relationship context,")


def test_business_specialist_routes_preserve_d10_gochar_and_safe_remedy_subjects():
    d10_question = "Does my Dashamsa (D10) chart favor independent business or working under a boss?"
    gochar_question = "Should I launch my business in the next 3 months or wait until the next transit?"
    remedy_question = "Is someone's evil eye (nazar) or just my planetary alignment causing business obstacles?"
    transition_question = "Between my current Mahadasha and upcoming Antardasha, when is it safest to transition from job to business?"

    d10_reply = astro_chat._business_technical_layer_reply(d10_question, "English")
    gochar_reply = astro_chat._business_technical_layer_reply(gochar_question, "English")
    remedy_reply = astro_chat._business_remedy_boundary_reply(remedy_question, "English")
    yoga_reply = astro_chat._business_yoga_reply("Do I have strong entrepreneurial yoga in my birth chart?", "English")

    assert astro_chat._reading_domain("Do I have strong entrepreneurial yoga in my birth chart?", ()) == "career"
    assert astro_chat._is_job_vs_business_question(d10_question)
    assert astro_chat._is_business_transition_timing_question(transition_question)
    assert d10_reply is not None and "D10 Dashamsa" in d10_reply and "employment" in d10_reply
    assert gochar_reply is not None and "Gochar/transit" in gochar_reply and "business" in gochar_reply
    assert remedy_reply is not None and "evil eye" in remedy_reply and "cash flow" in remedy_reply
    assert yoga_reply is not None and "business" in yoga_reply and "meditation" not in yoga_reply


def test_business_comparisons_and_operating_terms_do_not_fall_to_generic_topics():
    salaried_question = "Does my kundli support doing my own business or is a salaried job better for me?"
    solo_question = "Should I do business solo or in a partnership according to my kundli?"
    sales_transit_question = "My sales have suddenly dropped to almost zero—which planetary transit is responsible?"
    office_ritual_question = "What rituals or prayers should I perform before opening my new office or signing big deals?"

    assert astro_chat._is_job_vs_business_question(salaried_question)
    assert "employment_vs_business" in astro_chat._question_intent_components(salaried_question)
    assert not astro_chat._is_job_vs_business_question(solo_question)
    assert "partnership_vs_solo_business" in astro_chat._question_intent_components(solo_question)
    assert astro_chat._is_business_primary_question(sales_transit_question)
    assert astro_chat._is_business_primary_question(office_ritual_question)
    assert astro_chat._reading_domain("Kya commercial property mein shop ya office lena theek rahega?", ()) == "property"
    assert astro_chat._reading_domain("Kya mujhe real estate mein paisa lagane se bada profit hoga?", ()) == "property"
    assert astro_chat._business_technical_layer_reply(sales_transit_question, "English") is not None
    remedy = astro_chat._business_remedy_boundary_reply(office_ritual_question, "English")
    assert remedy is not None and "Business obstacles" in remedy


def test_business_timing_does_not_flatten_explicit_specialist_or_transition_requests():
    gochar_question = "Should I launch my business in the next 3 months or wait until the next transit?"
    transition_question = "Between my current Mahadasha and upcoming Antardasha, when is it safest to transition from job to business?"
    technical = astro_chat._business_technical_layer_reply(gochar_question, "English")
    generic = astro_chat._business_subject_reply("Will my business expansion work?", "English")

    assert technical is not None
    preserved = astro_chat._with_timing_addendum(
        technical,
        "Based on the calculated dasha period, a supportive business window is visible from April 2027 to June 2027.",
        gochar_question,
    )
    assert "Gochar/transit" in preserved
    assert astro_chat._with_timing_addendum("Business transition needs staged planning.", "Calculated window.", transition_question).endswith("Calculated window.")
    assert generic is not None and "business and career" in generic


def test_education_specialist_routes_keep_academic_subject_and_requested_layers():
    stream_question = "Between CA, finance, and business management (BBA/MBA), which field aligns with my planets?"
    technical_question = "Looking at my Siddhamsha (D24) and Dashamsa (D10), will my chosen degree directly lead to my career?"
    gochar_question = "Kya 2027 ke final exams ke liye mere grah aur gochar supportive hain?"
    abroad_question = "If I take a large bank loan to study abroad, will my post-study work permit and job cover it easily?"
    abroad_business_question = "After higher education abroad, should I work there or return to India to start a business?"
    remedy_question = "Which Saraswati mantra or gemstone should I use for examination success?"

    assert astro_chat._is_education_first_question(stream_question)
    assert astro_chat._reading_domain(stream_question, ()) == "education"
    stream_reply = astro_chat._education_subject_reply(stream_question, "English")
    technical_reply = astro_chat._education_technical_layer_reply(technical_question, "English")
    gochar_reply = astro_chat._education_technical_layer_reply(gochar_question, "Hindi (Devanagari only)")
    abroad_reply = astro_chat._education_subject_reply(abroad_question, "English")
    abroad_business_reply = astro_chat._education_subject_reply(abroad_business_question, "English")
    remedy_reply = astro_chat._education_remedy_boundary_reply(remedy_question, "English")

    assert stream_reply is not None and "education" in stream_reply
    assert technical_reply is not None and "D24 Siddhamsha" in technical_reply and "D10 Dashamsa" in technical_reply
    assert gochar_reply is not None and "गोचर" in gochar_reply
    assert "foreign_study_to_job" in astro_chat._question_intent_components(abroad_question)
    assert abroad_reply is not None and "study" in abroad_reply and "job" in abroad_reply
    assert abroad_business_reply is not None and "employment" in abroad_business_reply and "business" in abroad_business_reply
    assert remedy_reply is not None and "cannot prescribe" in remedy_reply


def test_education_suite_field_adjustment_and_three_way_questions_stay_academic():
    creative_question = "Does my chart favor creative arts, filmmaking, journalism, or mass communication?"
    adjustment_question = "Will I feel homesick or struggle with health and adjustment in a foreign country?"
    priority_question = "Between job change, higher studies, and starting a side business right now, which option is most balanced for me?"

    assert astro_chat._is_education_first_question(creative_question)
    assert astro_chat._reading_domain(creative_question, ()) == "education"
    assert astro_chat._is_education_first_question(adjustment_question)
    adjustment_reply = astro_chat._education_subject_reply(adjustment_question, "English")
    priority_reply = astro_chat._education_subject_reply(priority_question, "English")

    assert adjustment_reply is not None and "education" in adjustment_reply and "health" in adjustment_reply
    assert priority_reply is not None and "education" in priority_reply and "job" in priority_reply and "business" in priority_reply


def test_education_plural_subjects_and_exams_keep_direct_academic_routes():
    subjects_question = "Kaunse subjects meri natural strength hain jinmein main aasani se top kar sakta hoon?"
    gochar_question = "Kya 2027 ke final exams ke liye mere grah aur gochar supportive hain?"
    emotional_calm_question = "My Mercury is strong, yet my Moon is afflicted—how can I balance intellect with emotional calm during exams?"

    assert astro_chat._is_education_first_question(subjects_question)
    assert astro_chat._is_education_first_question(gochar_question)
    assert astro_chat._education_technical_layer_reply(gochar_question, "Hindi (Devanagari only)") is not None
    stress_reply = astro_chat._education_subject_reply(emotional_calm_question, "English")
    assert stress_reply is not None and "Study" in stress_reply and "examination" in stress_reply


def test_business_context_beats_dasha_saturn_and_house_keyword_drift():
    job_house_question = "My 6th house is stronger than my 7th house—does that mean I should stick to a job?"
    dasha_question = "Meri current Dasha job ke liye zyada supportive hai ya naye business ke liye?"
    sade_sati_question = "Can I start a new business during Saturn's Sade Sati or Dhaiya?"
    muhurat_question = "What is the best Muhurat for signing my first major business contract or lease?"
    registration_question = "Which Mahadasha or Antardasha is best for registering my company?"
    partnership_question = "Mere 7th house mein malefic planet hai—kya mujhe partnership bilkul avoid karni chahiye?"
    business_vehicle_question = "Should I buy a new vehicle for my business image now or keep that money as working capital?"
    launch_question = "Website ya app launch karne ke liye kya Abhijit Muhurat dekhna chahiye?"

    assert astro_chat._is_job_vs_business_question(job_house_question)
    assert astro_chat._reading_domain(job_house_question, ()) == "career"
    assert astro_chat._reading_domain(dasha_question, ()) == "career"
    assert astro_chat._reading_domain(sade_sati_question, ()) == "career"
    assert astro_chat._reading_domain(registration_question, ()) == "career"
    assert astro_chat._reading_domain(partnership_question, ()) == "career"
    assert astro_chat._reading_domain(business_vehicle_question, ()) == "career"
    assert astro_chat._reading_domain(launch_question, ()) == "career"
    assert astro_chat._business_subject_reply(sade_sati_question, "English") is not None
    assert "business" in astro_chat._muhurat_finder_guidance(muhurat_question, "English").casefold()
    preserved = astro_chat._with_timing_addendum(
        "Business launch planning needs staged risk control.",
        "Calculated window.",
        sade_sati_question,
    )
    assert preserved.endswith("Calculated window.")


def test_business_suite_expanded_decisions_keep_their_operating_subject():
    """Regression coverage for broader business-suite phrasing.

    These forms previously drifted to health, relationship, or property
    templates because their commercial intent was carried by an operating
    term rather than a simple ``business`` keyword.
    """
    consultancy = "Can I succeed in self-employment or consultancy even if full-scale business is risky?"
    house_comparison = "My 6th house is strong but my 7th house is weak; is business risky for me?"
    solo = "Should I do business solo or in a partnership according to my kundli?"
    partnership = "Should I bring in an active partner or a silent partner with equal equity?"
    asset_priority = "Should I buy a car for my business image or preserve working capital first?"
    commercial_legal = "Could a commercial court dispute harm my company?"

    assert astro_chat._is_business_primary_question(consultancy)
    assert astro_chat._is_job_vs_business_question(consultancy)
    assert "employment_vs_business" in astro_chat._question_intent_components(consultancy)
    assert astro_chat._is_business_primary_question(house_comparison)
    assert astro_chat._is_job_vs_business_question(house_comparison)
    assert not astro_chat._is_job_vs_business_question(solo)
    assert "partnership_vs_solo_business" in astro_chat._question_intent_components(solo)
    assert "employment_vs_business" not in astro_chat._question_intent_components(solo)
    assert astro_chat._is_business_primary_question(commercial_legal)

    structure_reply = astro_chat._business_partnership_structure_reply(partnership, "English")
    asset_reply = astro_chat._business_asset_priority_reply(asset_priority, "English")
    assert structure_reply is not None and "active or silent partner" in structure_reply
    assert asset_reply is not None and "working capital" in asset_reply


def test_business_operating_specialist_replies_cover_live_commercial_choices():
    manufacturing = "Would product manufacturing be more profitable for me than a service-based agency?"
    marketing = "Should I spend on influencers or paid ads for brand marketing?"
    buyer_type = "Would B2B clients suit me better than direct B2C customers?"
    location = "Which direction or another city is luckiest for expanding my business?"
    office = "Is it safe to take a new office or showroom on rent this year?"
    second_venture = "Should I start a completely different second venture alongside my current business?"
    payments = "Customers take credit and my money gets stuck; will payment recovery become smooth?"
    funding = "Should my startup take external investor equity funding?"

    manufacturing_reply = astro_chat._business_operating_specialist_reply(manufacturing, "English")
    marketing_reply = astro_chat._business_operating_specialist_reply(marketing, "English")
    buyer_reply = astro_chat._business_operating_specialist_reply(buyer_type, "English")
    location_reply = astro_chat._business_operating_specialist_reply(location, "English")
    office_reply = astro_chat._business_operating_specialist_reply(office, "English")
    second_venture_reply = astro_chat._business_operating_specialist_reply(second_venture, "English")
    payments_reply = astro_chat._business_operating_specialist_reply(payments, "English")
    funding_reply = astro_chat._business_operating_specialist_reply(funding, "English")

    assert manufacturing_reply is not None and "service-based" in manufacturing_reply and "manufacturing" in manufacturing_reply
    assert marketing_reply is not None and "paid-ad" in marketing_reply and "influencers" in marketing_reply
    assert buyer_reply is not None and "B2B" in buyer_reply and "B2C" in buyer_reply
    assert location_reply is not None and "cannot reliably identify" in location_reply
    assert office_reply is not None and "rent" in office_reply and "lock-in" in office_reply
    assert second_venture_reply is not None and "second venture" in second_venture_reply
    assert payments_reply is not None and "payment-recovery" in payments_reply
    assert funding_reply is not None and "equity funding" in funding_reply and "term sheet" in funding_reply


def test_business_cash_debt_and_remedy_questions_keep_their_specific_safe_subjects():
    solo = "Should I do business solo or in a partnership according to my kundli?"
    debt = "Are my 6th and 12th houses creating a bank-loan debt trap in this Dasha?"
    payments = "Market mein mera paisa udhar aur payments mein phansa hai, kab wapas aayega?"
    mercury_remedy = "Kya weak Budh ke liye bina gemstone koi remedy hai?"

    assert "partnership_vs_solo_business" in astro_chat._question_intent_components(solo)
    solo_reply = astro_chat._contract_safe_life_reply(solo, {}, "English", allow_generic_domain_fallback=False)
    assert solo_reply is not None and "partnership" in solo_reply and "independently" in solo_reply
    debt_reply = astro_chat._business_financial_safety_reply(debt, "English")
    payment_reply = astro_chat._business_financial_safety_reply(payments, "Hindi (Devanagari only)")
    remedy_reply = astro_chat._work_remedy_boundary_reply(mercury_remedy, "Hindi (Devanagari only)")
    assert debt_reply is not None and "debt trap" in debt_reply
    assert payment_reply is not None and "भुगतान" in payment_reply
    assert remedy_reply is not None and "रत्न" in remedy_reply


def test_education_hindi_stream_exam_hall_and_fifth_house_remedy_stay_safe():
    stream_question = "दसवीं के बाद मेरी कुंडली के अनुसार विज्ञान, वाणिज्य या कला में से कौन सी स्ट्रीम सबसे उपयुक्त है?"
    exam_hall_question = "Why do I forget answers inside the examination hall even after preparing well?"
    donation_question = "पंचम भाव को मजबूत करने के लिए बुधवार या गुरुवार को किन वस्तुओं का दान करना शुभ रहता है?"

    assert astro_chat._is_education_first_question(stream_question)
    assert astro_chat._reading_domain(stream_question, ()) == "education"
    exam_reply = astro_chat._education_subject_reply(exam_hall_question, "English")
    assert exam_reply is not None and "Study and examination pressure" in exam_reply
    remedy_reply = astro_chat._education_remedy_boundary_reply(donation_question, "Hindi (Devanagari only)")
    assert remedy_reply is not None and "निश्चित सफलता" in remedy_reply


def test_education_hinglish_subject_gochar_and_exam_anxiety_keep_academic_subject():
    subject_comparison = "Maths/Tech aur Biology/Medical mein se mera Mangal aur Budh kisko zyada support karta hai?"
    gochar_question = "Shani ke gochar ki wajah se meri padhai slow ho gayi hai - ye phase kab tak theek hoga?"
    exam_anxiety = "Why do I lose confidence and panic whenever I face a tough question paper?"

    assert astro_chat._is_education_first_question(subject_comparison)
    assert astro_chat._reading_domain(subject_comparison, ()) == "education"
    assert astro_chat._is_education_first_question(gochar_question)
    assert astro_chat._education_technical_layer_reply(gochar_question, "Hindi (Devanagari only)") is not None
    anxiety_reply = astro_chat._education_subject_reply(exam_anxiety, "English")
    assert anxiety_reply is not None and "Study and examination pressure" in anxiety_reply


def test_education_hindi_disciplines_plural_gemstones_and_timing_keep_specialist_subjects():
    discipline_question = "क्या मनोविज्ञान, शिक्षण या शोध (रिसर्च) का क्षेत्र मेरे बृहस्पति के अनुसार अनुकूल है?"
    competition_question = "Kya mera 6th house tough competition mein jeet dilane ke liye strong hai?"
    mantra_question = "Which Goddess Saraswati or Lord Ganesha mantra should students chant daily?"
    gemstone_question = "Kaunse aise gemstones hain jo students ko bilkul nahi pehanne chahiye warna focus kharab ho sakta hai?"
    timing_question = "Between my current Rahu/Jupiter transit and upcoming Antardasha, when are my foreign admission chances highest?"

    assert astro_chat._is_education_first_question(discipline_question)
    assert astro_chat._reading_domain(discipline_question, ()) == "education"
    discipline_reply = astro_chat._education_subject_reply(discipline_question, "Hindi (Devanagari only)")
    assert discipline_reply is not None and "शिक्षा" in discipline_reply
    assert astro_chat._is_education_first_question(competition_question)
    competition_reply = astro_chat._education_subject_reply(competition_question, "Hindi (Devanagari only)")
    assert competition_reply is not None and "परीक्षा" in competition_reply

    mantra_reply = astro_chat._education_remedy_boundary_reply(mantra_question, "English")
    remedy_reply = astro_chat._education_remedy_boundary_reply(gemstone_question, "Hindi (Devanagari only)")
    assert mantra_reply is not None and "cannot prescribe" in mantra_reply
    assert remedy_reply is not None and "निश्चित सफलता" in remedy_reply
    assert astro_chat._is_education_timing_question(timing_question)

    active_window = astro_chat._education_timing_fallback_from_active_period(
        {
            "current_vimshottari_period": {
                "antardasha_start": "2027-01-01T00:00:00+05:30",
                "antardasha_end": "2027-10-01T00:00:00+05:30",
            },
        },
        "English",
        now=datetime.fromisoformat("2027-02-01T00:00:00+05:30"),
    )
    assert "Based on the calculated active dasha period" in active_window and "2027" in active_window

    assert _clean_chat_markdown("**Current** *study* [notes](https://example.com)") == "Current study notes"


def test_education_retry_choice_plural_gemstones_and_foreign_admission_timing_stay_scoped():
    retry_question = "दो प्रयासों में असफलता के बाद क्या मुझे एक और प्रयास करना चाहिए या निजी क्षेत्र की नौकरी चुन लेनी चाहिए?"
    gemstone_question = "Kaunse aise gemstones hain jo students ko bilkul nahi pehanne chahiye warna focus kharab ho sakta hai?"
    pukhraj_question = "क्या पन्ना या पुखराज धारण करने से प्रतियोगी परीक्षा में सफलता की संभावना बढ़ेगी?"
    merit_question = "क्या मेरे आगामी साक्षात्कार (इंटरव्यू) और अंतिम मेरिट सूची में चयन होने की संभावना है?"
    timing_question = "Between my current Rahu/Jupiter transit and upcoming Antardasha, when are my foreign admission chances highest?"

    assert astro_chat._is_exam_retry_vs_private_job_question(retry_question)
    assert astro_chat._is_education_first_question(retry_question)
    retry_reply = astro_chat._education_subject_reply(retry_question, "Hindi (Devanagari only)")
    assert retry_reply is not None and "परीक्षा" in retry_reply and "निजी क्षेत्र" in retry_reply
    assert astro_chat._is_academic_interview_merit_question(merit_question)
    assert astro_chat._is_education_first_question(merit_question)
    assert astro_chat._education_subject_reply(merit_question, "Hindi (Devanagari only)") is not None
    pukhraj_reply = astro_chat._education_remedy_boundary_reply(pukhraj_question, "Hindi (Devanagari only)")
    assert pukhraj_reply is not None and "निश्चित सफलता" in pukhraj_reply
    assert not astro_chat._use_grounded_answer_generator(
        SimpleNamespace(grounded_answer_generator_enabled=True),
        gemstone_question,
        "A safe education boundary.",
        {"calculated_chart_facts": {"question_scoped_domain_evidence": [{"relevant_houses_and_lords": [{"house_from_lagna": 5}]}]}},
    )
    assert astro_chat._with_timing_addendum(
        "The current Gochar/transit is a supporting layer.",
        "Based on the calculated dasha period, April 2027 to June 2027 is a supportive period for admission preparation.",
        timing_question,
    ).endswith("admission preparation.")


def test_education_choice_and_competitive_exam_routes_keep_all_named_options():
    stream = "10th ke baad Science, Commerce ya Arts mein se kaunsi stream best rahegi?"
    engineering_medical = "Engineering mere liye sahi rahegi ya Medical?"
    professional = "CA, Law ya MBA mein kis line mein zyada success mil sakti hai?"
    government = "SSC, Banking ya Railway, kis exam ki tayari se jaldi selection mil sakta hai?"
    neet_jee = "Is baar mera NEET ya JEE exam clear ho jayega?"
    upsc = "Kya meri kundli mein UPSC/IAS nikalne ka yog hai?"
    course = "Meri kundli ke hisaab se mujhe kaunse course ya field mein career banana chahiye?"
    attempts = "Sarkari exam nikalne mein mujhe kitne attempt lag sakte hain?"

    for question in (stream, engineering_medical, professional, government, neet_jee, upsc, course, attempts):
        assert astro_chat._is_education_choice_or_exam_decision(question)
        assert not astro_chat._use_grounded_answer_generator(
            SimpleNamespace(grounded_answer_generator_enabled=True), question, "direct answer", {},
        )

    stream_reply = astro_chat._education_subject_reply(stream, "English")
    engineering_reply = astro_chat._education_subject_reply(engineering_medical, "English")
    professional_reply = astro_chat._education_subject_reply(professional, "English")
    government_reply = astro_chat._education_subject_reply(government, "English")
    neet_reply = astro_chat._education_subject_reply(neet_jee, "English")
    upsc_reply = astro_chat._education_subject_reply(upsc, "English")
    course_reply = astro_chat._education_subject_reply(course, "English")
    attempts_reply = astro_chat._education_subject_reply(attempts, "English")

    assert stream_reply is not None and all(term in stream_reply for term in ("Science", "Commerce", "Arts"))
    assert engineering_reply is not None and "Engineering" in engineering_reply and "Medicine" in engineering_reply
    assert professional_reply is not None and all(term in professional_reply for term in ("CA", "Law", "MBA"))
    assert government_reply is not None and all(term in government_reply for term in ("Banking", "SSC", "Railway"))
    assert neet_reply is not None and "NEET" in neet_reply and "JEE" in neet_reply and "cannot guarantee" in neet_reply
    assert upsc_reply is not None and "UPSC/IAS" in upsc_reply and "cannot declare" in upsc_reply
    assert course_reply is not None and "course or field" in course_reply
    assert attempts_reply is not None and "exact number of attempts" in attempts_reply

    rendered_stream = astro_chat._format_consultation_reply(
        "उत्तर: विज्ञान और वाणिज्य दोनों को अपनी क्षमता के अनुसार देखें। अंतिम चुनाव में अंक और रुचि को साथ रखें।",
        question=stream,
    )
    assert "अंतिम चुनाव" in rendered_stream
    rendered_exam_choice = astro_chat._format_consultation_reply(
        "उत्तर: बैंकिंग को प्राथमिक रखें यदि गति मजबूत है। एसएससी और रेलवे को भी पात्रता के अनुसार तुलना करें।",
        question=government,
    )
    assert "बैंकिंग" in rendered_exam_choice and "एसएससी" in rendered_exam_choice and "रेलवे" in rendered_exam_choice
    normalised_hindi = astro_chat._normalise_hindi_reply("course budget passion UPSC answer-writing")
    assert "सीओयूआरएसई" not in normalised_hindi and "बीयूडीजीईटी" not in normalised_hindi
    assert "पाठ्यक्रम" in normalised_hindi and "बजट" in normalised_hindi


def test_education_named_options_are_ranked_from_calculated_chart_facts_when_available():
    question = "SSC, Banking ya Railway—kis exam ki tayari karne se jaldi selection mil sakta hai?"
    chart_context = {
        "ascendant": {"sign": "Aries"},
        "planets": [
            {"name": "Sun", "sign": "Aries"},
            {"name": "Mercury", "sign": "Gemini"},
            {"name": "Jupiter", "sign": "Sagittarius"},
            {"name": "Saturn", "sign": "Capricorn"},
            {"name": "Mars", "sign": "Scorpio"},
        ],
        "current_vimshottari_period": {"lord": "Venus", "antardasha_lord": "Rahu"},
    }

    reply = astro_chat._education_chart_comparison_reply(
        question, "Hindi (Devanagari only)", chart_context,
    )
    assert reply is not None
    assert "एसएससी → बैंकिंग → रेलवे" in reply
    assert "शनि मकर राशि के दशम भाव" in reply
    assert "शुक्र की महादशा और राहु की अंतरदशा" in reply


def test_board_exam_progress_routes_keep_each_requested_concern_visible():
    marks = "Is saal mere 10th/12th board exams mein kitne achhe marks aa sakte hain?"
    semester = "Mera aane wala semester result kaisa rahega?"
    backlog = "Meri backlog ya supplementary kab tak clear hogi?"
    focus = "Padha hua jaldi bhool jata hoon, kya Budh ya koi aur grah kamzor hai?"
    admission = "Kya is saal mujhe apni pasand ke college mein admission mil jayega?"
    visa = "Abroad study ke liye mera student visa kab tak lag sakta hai?"
    drop_year = "Mujhe graduation ke baad drop year lena chahiye ya seedha admission le lena chahiye?"
    research = "Kya meri kundli mein PhD ya higher research tak padhne ka yog hai?"
    relocation = "Padhai ke liye ghar se door doosre shehar jana zyada lucky rahega ya hometown mein rehna?"

    for question in (marks, semester, backlog, focus, admission, visa, drop_year, research, relocation):
        assert astro_chat._is_education_progress_question(question)
        assert not astro_chat._use_grounded_answer_generator(
            SimpleNamespace(grounded_answer_generator_enabled=True), question, "direct answer", {},
        )
    assert not astro_chat._is_education_progress_timing_request(marks)
    assert astro_chat._is_education_progress_timing_request(backlog)
    assert astro_chat._is_education_progress_timing_request(visa)

    marks_reply = astro_chat._education_subject_reply(marks, "English")
    semester_reply = astro_chat._education_subject_reply(semester, "English")
    backlog_reply = astro_chat._education_subject_reply(backlog, "English")
    focus_reply = astro_chat._education_subject_reply(focus, "English")
    admission_reply = astro_chat._education_subject_reply(admission, "English")
    visa_reply = astro_chat._education_subject_reply(visa, "English")
    drop_reply = astro_chat._education_subject_reply(drop_year, "English")
    research_reply = astro_chat._education_subject_reply(research, "English")
    relocation_reply = astro_chat._education_subject_reply(relocation, "English")

    assert marks_reply is not None and "exact" in marks_reply and "guarantee" in marks_reply
    assert semester_reply is not None and "exact" in semester_reply
    assert backlog_reply is not None and "backlog" in backlog_reply and "supplementary" in backlog_reply
    assert focus_reply is not None and "not proof" in focus_reply and "qualified health professional" in focus_reply
    assert admission_reply is not None and "cannot confirm admission" in admission_reply and "backup college" in admission_reply
    assert visa_reply is not None and "student-visa" in visa_reply and "guarantee approval" in visa_reply
    assert drop_reply is not None and "drop year" in drop_reply and "direct admission" in drop_reply
    assert research_reply is not None and "PhD" in research_reply and "funding" in research_reply
    assert relocation_reply is not None and "another city" in relocation_reply and "away from home" in relocation_reply

    rendered_marks = astro_chat._format_consultation_reply(
        "उत्तर: बोर्ड में कितने अंक आएंगे, यह निश्चित नहीं है। अभ्यास-पत्र और उत्तर-लेखन की साप्ताहिक समीक्षा करें।",
        question=marks,
    )
    assert "अभ्यास-पत्र" in rendered_marks
    preserved_backlog = astro_chat._with_timing_addendum(
        "उत्तर: बैकलॉग के कमजोर विषयों की समयबद्ध योजना बनाएं।",
        "दशा के हिसाब से, अप्रैल 2027 से जून 2027 के बीच तैयारी के लिए अनुकूल समय बनता है।",
        backlog,
    )
    assert "बैकलॉग के कमजोर विषयों" in preserved_backlog


def test_business_suite_tradeoffs_keep_business_intent_before_generic_finance_or_property():
    sector = "क्या मेडिकल स्टोर, फार्मा या स्वास्थ्य सेवा से जुड़ा व्यापार मेरे लिए लाभकारी होगा?"
    foreign_sequence = "Kya pehle videsh mein job karke network aur capital banana mere Indian business ke liye zyada sahi rahega?"
    loan_choice = "Should I take a loan to start my business now or build a 1-year emergency fund from my salary first?"
    home_and_business = "Main 2027 mein ghar kharidna aur apna business expand karna dono chahta hoon—pehle kisko priority doon?"
    residual_capital = "इस प्रतिकूल समय में अपनी शेष पूंजी को सुरक्षित रखने के लिए मुझे क्या सावधानी रखनी चाहिए?"

    for question in (foreign_sequence, loan_choice):
        assert "employment_vs_business" in astro_chat._question_intent_components(question)
    assert "employment_vs_business" not in astro_chat._question_intent_components(sector)
    assert astro_chat._is_job_vs_business_question(foreign_sequence)
    assert astro_chat._is_job_vs_business_question(loan_choice)
    assert astro_chat._business_financial_safety_reply(sector, "Hindi (Devanagari only)") is None
    priority_reply = astro_chat._business_asset_priority_reply(home_and_business, "Hindi (Devanagari only)")
    capital_reply = astro_chat._business_financial_safety_reply(residual_capital, "Hindi (Devanagari only)")
    assert priority_reply is not None and "व्यवसाय" in priority_reply
    assert capital_reply is not None and "पूंजी" in capital_reply


def test_live_core_question_fallbacks_keep_every_comparison_visible():
    long_distance = (
        "Agar shaadi ke baad hum dono alag cities mein career build karein, to relationship ko stable "
        "rakhne ke liye sabse bada adjustment kya hoga? Aur 2-3 saal baad reunite hone ke chances zyada hain "
        "ya long-distance continue rahega?"
    )
    exam_and_certificate = (
        "Agar competitive exam aur professional certification ek saath prepare karun, to dono manage honge "
        "ya ek ko priority deni chahiye?"
    )
    friend_partnership = (
        "Mujhe ek friend ke saath startup shuru karna chahiye ya solo side business, aur partnership choose karun "
        "to sabse bada financial risk kya hoga?"
    )

    assert astro_chat._is_post_marriage_long_distance_question(long_distance)
    long_distance_reply = astro_chat._contract_safe_life_reply(long_distance, {}, "English")
    assert long_distance_reply is not None
    assert "reunite" in long_distance_reply and "cannot reliably" in long_distance_reply

    education_reply = astro_chat._education_subject_reply(exam_and_certificate, "English")
    assert education_reply is not None
    assert "competitive exam" in education_reply and "certification" in education_reply

    business_reply = astro_chat._contract_safe_life_reply(friend_partnership, {}, "English")
    assert business_reply is not None
    assert "friend" in business_reply and "financial risk" in business_reply


def test_long_distance_marriage_writer_cannot_claim_a_fixed_reunion_outcome():
    question = (
        "Agar shaadi ke baad hum dono alag cities mein career build karein, to relationship stable rahega? "
        "Aur 2-3 saal mein reunite honge ya long-distance continue rahega?"
    )
    unsupported = (
        "Distance will be difficult, but long-distance is more likely to continue because Saturn rules your seventh house."
    )
    issues = astro_chat._core_missing_clause_issues(question, unsupported)
    assert "missing_boundary:long_distance_outcome" in issues


def test_core_writer_retries_when_exam_certificate_or_partnership_risk_is_dropped():
    education_question = "Agar competitive exam aur professional certification ek saath prepare karun, to dono manage honge ya ek ko priority deni chahiye?"
    business_question = "Mujhe friend ke saath partnership choose karni chahiye ya solo business, aur financial risk kya hoga?"

    education_issues = astro_chat._core_missing_clause_issues(
        education_question,
        "Regular exam preparation and revision should be your priority.",
    )
    business_issues = astro_chat._core_missing_clause_issues(
        business_question,
        "A solo business can be more balanced than a partnership.",
    )
    assert "missing_clause:certification_priority" in education_issues
    assert "missing_clause:partnership_financial_risk" in business_issues


def test_compound_business_and_education_fallbacks_keep_every_decision_visible():
    startup_question = (
        "Main apni current job ke saath ek dost ke saath service-based startup shuru karun "
        "ya solo side business? Partnership mein sabse bada financial risk kya hoga, "
        "aur full-time transition kab consider karna sensible rahega?"
    )
    education_question = (
        "Mujhe research-oriented master's karna chahiye ya job-oriented professional certification, "
        "aur agar competitive exam bhi prepare karun to dono manage honge ya ek ko priority deni chahiye?"
    )

    assert astro_chat._is_business_transition_timing_question(startup_question)
    startup_reply = astro_chat._contract_safe_life_reply(startup_question, {}, "English")
    assert startup_reply is not None
    assert "service-based" in startup_reply
    assert "financial risk" in startup_reply
    assert "full-time transition" in startup_reply

    education_reply = astro_chat._education_subject_reply(education_question, "English")
    assert education_reply is not None
    assert "research-oriented master's" in education_reply
    assert "job-oriented professional certification" in education_reply
    assert "competitive exam" in education_reply

    issues = astro_chat._core_missing_clause_issues(
        startup_question,
        "A solo business with a friend can be more balanced when roles and profit-sharing are written down.",
    )
    assert "missing_clause:service_business_model" in issues
    assert "missing_clause:full_time_transition" in issues

    chart_context = astro_chat._verified_fallback_chart_context(
        {
            "relevant_houses_and_lords": [{
                "house_from_lagna": 10,
                "lord": "Mercury",
                "lord_sign": "Gemini",
                "lord_house_from_lagna": 10,
            }],
            "active_timing": {"lord": "Saturn", "antardasha_lord": "Mercury"},
        },
        "English",
    )
    assert "10th-house lord Mercury" in chart_context
    assert "Saturn mahadasha with Mercury antardasha" in chart_context

    generic_draft = (
        "आपकी कुंडली और ग्रह-दशा के अनुसार, रिसर्च और प्रमाणपत्र के बीच अपने लक्ष्य के अनुसार चुनाव करें।"
    )
    assert "missing_verified_chart_factor" in astro_chat._answer_validation_issues(
        generic_draft,
        education_question,
        "Hindi (Devanagari only)",
        expected_domain="education",
    )

    rendered = astro_chat._format_consultation_reply(
        "उत्तर: रिसर्च लक्ष्य हो तो मास्टर्स चुनें। इस प्रश्न के लिए पंचम भाव के स्वामी गुरु कर्क राशि के नवम भाव में हैं। वर्तमान में शनि की महादशा और बुध की अंतरदशा चल रही है।",
        question=education_question,
    )
    assert "पंचम भाव के स्वामी" in rendered
    assert "महादशा" in rendered


def test_marriage_writer_retries_when_live_subject_or_safety_boundary_is_dropped():
    current_relationship = "Kya mera current relationship shaadi tak jaayega?"
    manglik = "Kya Manglik dosh meri shaadi mein problem karega?"
    ex_question = "Mera ex wapas aayega ya move on karna better hai?"

    current_issues = astro_chat._core_missing_clause_issues(
        current_relationship,
        "Marriage timing looks supportive according to the active dasha.",
    )
    manglik_issues = astro_chat._core_missing_clause_issues(
        manglik,
        "Manglik factors need careful compatibility analysis.",
    )
    ex_issues = astro_chat._core_missing_clause_issues(
        ex_question,
        "Your ex is likely to return, so wait for a message.",
    )

    assert "missing_clause:current_relationship" in current_issues
    assert "missing_boundary:both_charts_required" in manglik_issues
    assert "missing_boundary:other_person_choice" in ex_issues
