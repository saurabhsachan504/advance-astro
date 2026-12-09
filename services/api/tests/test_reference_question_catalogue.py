"""Regression catalogue for the 100-question VEDA Astro consultation brief.

These questions come from the approved editorial reference.  The catalogue
checks deterministic routing and answer contracts; it deliberately does not
assert a single prediction, because planets and timing vary by birth chart.
"""

import pytest

from app.astro_chat import _answer_shape, _question_intent, _reading_domain, _response_language
from app.rag import infer_topics
from app.reference_question_catalogue import (
    QUESTION_BANK_500_CATEGORY_COUNTS,
    QUESTION_BANK_500_ROUTING_SAMPLES,
    REFERENCE_QUESTION_CATALOGUE as APP_REFERENCE_QUESTION_CATALOGUE,
)


# question, intended chart-reading domain, asks explicitly for timing
REFERENCE_QUESTION_CATALOGUE = (
    ("Meri shaadi kab hogi?", "relationships", True),
    ("Meri love marriage hogi ya arranged marriage?", "relationships", False),
    ("Mera jeevan-saathi dikhne mein aur nature mein kaisa hoga?", "relationships", False),
    ("Spouse kis direction ya kis shehar se aayega?", "relationships", False),
    ("Shaadi ke baad meri life kaisi rahegi?", "relationships", False),
    ("Meri shaadi mein itni deri kyun ho rahi hai?", "relationships", False),
    ("Kya meri kundali mein Manglik dosh hai?", "relationships", False),
    ("Kya meri kundali mein do shaadi ke yog hain?", "relationships", False),
    ("Kya mere aur mere partner ke beech divorce ya separation ke yog hain?", "relationships", False),
    ("Kya mera partner loyal rahega?", "relationships", False),
    ("Kya mera ex-partner wapas aayega?", "relationships", False),
    ("Mera breakup kab tak heal hoga aur naya relationship kab shuru hoga?", "relationships", True),
    ("Kya meri kundali mein inter-caste ya inter-religion marriage ke yog hain?", "relationships", False),
    ("Kya meri family meri love marriage ke liye maan jayegi?", "relationships", False),
    ("Meri aur mere partner ki kundali ke kitne gun mil rahe hain?", "relationships", False),
    ("Nadi dosh ya Bhakoot dosh ka kya asar hai?", "relationships", False),
    ("Shaadi ke baad in-laws ke saath rishta kaisa rahega?", "relationships", False),
    ("Meri shaadi kis umar mein hogi?", "relationships", True),
    ("Kya mujhe shaadi ke baad financial growth milegi?", "relationships", False),
    ("Rishta pakka hote-hote kyun toot jaata hai?", "relationships", False),
    ("Meri naukri kab lagegi?", "career", True),
    ("Meri kundali mein sarkari naukri ke yog hain?", "career", False),
    ("Sarkari naukri kab tak lagne ke yog hain?", "career", True),
    ("Mere liye kaunsa career field best rahega?", "career", False),
    ("Meri promotion kab hogi?", "career", True),
    ("Mujhe job change kab karna chahiye?", "career", True),
    ("Kya mujhe apni current job chhod deni chahiye?", "career", False),
    ("Office mein boss aur colleagues ke saath relation kaisa rahega?", "career", False),
    ("Kya meri job mein transfer ke yog hain?", "career", False),
    ("Career mein itni instability kyun aa rahi hai?", "career", False),
    ("Kya mera interview clear ho jayega?", "career", False),
    ("Kya mujhe remote ya MNC job milegi?", "career", False),
    ("Meri salary growth kab badhegi?", "wealth", True),
    ("Kya main civil services crack kar paunga?", "career", False),
    ("Kya mujhe defence, police ya judiciary mein safalta milegi?", "career", False),
    ("Career mein bada breakthrough kab aayega?", "career", True),
    ("Kya meri kundali mein Rajyog hai jo mujhe high position dega?", "career", False),
    ("Retirement ke baad meri career life kaisi rahegi?", "career", False),
    ("Mere liye job achhi rahegi ya business?", "career", False),
    ("Mujhe kis cheez ka business karna chahiye?", "career", False),
    ("Naya business shuru karne ka sahi samay kab hai?", "career", True),
    ("Mera business loss mein kyun chal raha hai?", "career", False),
    ("Business mein profit aur growth kab shuru hogi?", "career", True),
    ("Kya mujhe partnership mein business karna chahiye ya akela?", "career", False),
    ("Kya mera business partner mujhe dhokha dega?", "career", False),
    ("Kya mujhe is business mein naya investment karna chahiye?", "career", False),
    ("Startup shuru karne ke liye meri kundali kitni strong hai?", "career", False),
    ("Family business join karna mere liye kaisa rahega?", "career", False),
    ("Kya mera ruka hua paisa business mein wapas aayega?", "career", False),
    ("Real estate, trading, ya food business mere liye kaisa rahega?", "career", False),
    ("Business expansion ke liye kaunsa mahina shubh hai?", "career", True),
    ("Kya mujhe business loan lena chahiye?", "career", False),
    ("Meri financial condition kab sudhregi?", "wealth", True),
    ("Kya meri kundali mein crorepati ya ameer banne ke yog hain?", "wealth", False),
    ("Mere paas paisa tikta kyun nahi hai?", "wealth", False),
    ("Mujh par chadha hua karz kab utrega?", "wealth", True),
    ("Kya mujhe share market ya trading se profit hoga?", "wealth", False),
    ("Kya mujhe paitrik sampatti milegi?", "wealth", False),
    ("Meri kundali mein kaun-kaun se Dhana Yog hain?", "wealth", False),
    ("Kya mujhe achanak dhan laabh ke yog hain?", "wealth", False),
    ("Mera ruka hua paisa kab wapas milega?", "wealth", True),
    ("Kya mujhe kisi ko paisa udhar dena chahiye?", "wealth", False),
    ("Meri life ka sabse rich phase kab aayega?", "wealth", True),
    ("Financial losses se bachne ke liye kya karun?", "wealth", False),
    ("Mujhe 10th/12th ke baad kaunsi stream leni chahiye?", "education", False),
    ("Kya mera competitive exam clear hoga?", "education", False),
    ("Mera padhai mein mann kyun nahi lagta?", "education", False),
    ("Kya meri kundali mein higher studies ke yog hain?", "education", False),
    ("Kya mujhe scholarship milegi?", "education", False),
    ("Exam mein baar-baar kam number aane ka kya kaaran hai?", "education", False),
    ("Kya main apni field change karun?", "education", False),
    ("Padhai mein focus badhane ke liye kya karun?", "education", False),
    ("Kya meri kundali mein videsh yatra ke yog hain?", "foreign", False),
    ("Kya main videsh mein permanently settle ho paunga?", "foreign", False),
    ("Videsh jaane ka yog kab tak banega?", "foreign", True),
    ("Kya mujhe foreign mein job ya study visa milega?", "foreign", False),
    ("Mera visa baar-baar reject kyun ho raha hai?", "foreign", False),
    ("Kis country mein jaana mere liye lucky rahega?", "foreign", False),
    ("Videsh jaakar mujhe safalta milegi ya India mein rehna better hai?", "foreign", False),
    ("Meri kundali mein santan sukh ke yog kab hain?", "children", True),
    ("Meri santan kaisi hogi aur uska bhavishya kaisa rahega?", "children", False),
    ("Bachchon ki health aur career kaisa rahega?", "children", False),
    ("Mere aur mere mata-pita ke beech matbhed kyun rehte hain?", "family", False),
    ("Ghar mein kalesh aur ashanti kyun bani rehti hai?", "family", False),
    ("Mera khud ka ghar kab banega?", "property", True),
    ("Mujhe property ya zameen kab kharidni chahiye?", "property", True),
    ("Kya meri gaadi kharidne ka yog abhi ban raha hai?", "property", False),
    ("Kya meri kundali mein court case ya property dispute jeetne ke yog hain?", "legal", False),
    ("Mere bhai-behnon ke saath relation kaisa rahega?", "family", False),
    ("Ghar ke Vastu ya Pitra dosh ka kya asar pad raha hai?", "family", False),
    ("Meri health itni kharab kyun rehti hai aur kab tak theek hogi?", "health", True),
    ("Mujhe itna mental stress aur overthinking kyun hoti hai?", "health", False),
    ("Abhi meri kaunsi Mahadasha aur Antardasha chal rahi hai?", None, False),
    ("Mujh par Shani ki Sade Sati kab tak chalegi?", None, True),
    ("Meri kundali mein Kaal Sarpa dosh ya Pitra dosh hai kya?", "family", False),
    ("Mere liye kaunsa gemstone pehnna shubh hai?", "remedies", False),
    ("Mere liye kaunsa Rudraksha best rahega?", "remedies", False),
    ("Mera Ishta Devta kaun hain?", "remedies", False),
    ("Mera lucky colour, lucky number aur lucky day kaunsa hai?", "remedies", False),
    ("Mere sabhi bante kaam kyun ruk jaate hain?", None, False),
)


def test_reference_catalogue_contains_every_approved_question():
    assert len(REFERENCE_QUESTION_CATALOGUE) == 100
    assert APP_REFERENCE_QUESTION_CATALOGUE == REFERENCE_QUESTION_CATALOGUE


def test_500_question_bank_categories_are_all_represented_by_safe_routing_samples():
    assert sum(count for _, count in QUESTION_BANK_500_CATEGORY_COUNTS) == 500
    assert {domain for _, domain in QUESTION_BANK_500_ROUTING_SAMPLES} == {
        "career", "wealth", "relationships", "education", "foreign", "health",
        "property", "family", "legal", "remedies", "yoga",
    }
    for question, expected_domain in QUESTION_BANK_500_ROUTING_SAMPLES:
        assert _reading_domain(question, infer_topics(question)) == expected_domain


@pytest.mark.parametrize("question, expected_domain, asks_for_timing", REFERENCE_QUESTION_CATALOGUE)
def test_reference_catalogue_routes_to_the_intended_reading_scope(question, expected_domain, asks_for_timing):
    assert _response_language(question).startswith("Hindi")
    assert _reading_domain(question, infer_topics(question)) == expected_domain
    assert (_question_intent(question) == "timing") is asks_for_timing


@pytest.mark.parametrize("question, expected_domain, _", REFERENCE_QUESTION_CATALOGUE)
def test_reference_catalogue_answer_contract_never_includes_remedies(question, expected_domain, _):
    shape = _answer_shape(question, expected_domain).casefold()
    if expected_domain == "remedies":
        assert "do not prescribe" in shape
        return
    assert "remedy" not in shape
    assert "mantra" not in shape
    assert "donation" not in shape
