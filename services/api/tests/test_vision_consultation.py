from app.vision import VISUAL_CONSULTATION_SYSTEM_PROMPT, visual_consultation_prompt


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
