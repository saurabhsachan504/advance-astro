from app.vision import VISUAL_CONSULTATION_SYSTEM_PROMPT, visual_consultation_prompt, visual_context_for_chart


def test_visual_consultation_uses_a_warm_but_bounded_style():
    assert "two or three short, natural paragraphs" in VISUAL_CONSULTATION_SYSTEM_PROMPT
    assert "clear Hindi (Devanagari)" in VISUAL_CONSULTATION_SYSTEM_PROMPT
    assert "birth kundli, current dasha, and gochar calculations" in VISUAL_CONSULTATION_SYSTEM_PROMPT
    assert "Do not claim marriage, job" in VISUAL_CONSULTATION_SYSTEM_PROMPT
    assert "Do not invent a line" in VISUAL_CONSULTATION_SYSTEM_PROMPT


def test_visual_prompt_keeps_the_image_subject_explicit():
    prompt = visual_consultation_prompt("palm")

    assert "user-consented palm image" in prompt
    assert "Do not predict" in prompt


def test_visual_prompt_can_classify_the_uploaded_subject_for_chat():
    prompt = visual_consultation_prompt("auto")

    assert "determine whether the uploaded image is a palm or a face" in prompt


def test_visual_context_cannot_be_used_as_a_timing_source():
    context = visual_context_for_chart("palm", "A line is visibly curved.")

    assert "optional palm image" in context
    assert "not use it as evidence" in context
    assert "only from the calculated birth chart, dasha, and gochar facts" in context
