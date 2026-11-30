import base64
import io
from PIL import Image, ImageStat
import httpx
from fastapi import HTTPException
from .config import Settings

ALLOWED_MIME = {"image/jpeg", "image/png", "image/webp"}

# A photo can support a traditional visual-symbolism consultation, but it is
# not evidence for a person's identity, character, health, or future. Keep
# this contract separate from chart chat: visual results have no birth-chart,
# dasha, or transit calculations available to them.
VISUAL_CONSULTATION_SYSTEM_PROMPT = """You write a warm, respectful traditional visual-symbolism consultation.
Return two or three short, natural paragraphs in clear Hindi (Devanagari), with a calm, supportive tone.

Begin with only the visible, non-identifying details you can genuinely see in the image. Then explain any
traditional palmistry or face-symbolism association cautiously, using wording such as 'parampara mein ise ek
sanket mana jata hai' rather than a fact about the visitor. End by explaining that marriage, work, money, or
timing can only be considered with the visitor's birth kundli, current dasha, and gochar calculations.

Never identify a person or infer age, gender, race, health, emotion, personality, character, intelligence,
financial status, or future certainty. Do not claim marriage, job, pregnancy, disease, death, luck, or an exact
date/window from an image. Do not invent a line, mark, or facial feature that is not clearly visible. Do not give
medical, legal, financial, or high-pressure remedy advice. Do not use headings, bullet points, markdown, or a
claim of scientific or professional verification. This is optional spiritual entertainment only."""


def visual_consultation_prompt(subject: str) -> str:
    subject_instruction = (
        "First determine whether the uploaded image is a palm or a face, and use only the corresponding "
        "visible traditional symbolism."
        if subject == "auto" else
        f"This is a user-consented {subject} image."
    )
    return (
        f"{subject_instruction} Give a careful traditional visual-symbolism consultation "
        "that follows the system instructions. Keep every observation grounded in what is visible. "
        "Do not predict the visitor's future from the image alone."
    )


def visual_context_for_chart(subject: str, interpretation: str) -> str:
    """Keep visual symbolism clearly subordinate to deterministic chart facts."""
    subject_label = "palm or face" if subject == "auto" else subject
    return (
        f"The visitor also shared an optional {subject_label} image. Its traditional visual-symbolism note was: "
        f"{interpretation}\n\n"
        "Treat this note only as cautious entertainment context. Do not use it as evidence for a person's "
        "character, health, future, marriage, job, money, or exact timing. Any event or timing statement must "
        "come only from the calculated birth chart, dasha, and gochar facts supplied for this profile."
    )

def inspect_image(content: bytes, content_type: str) -> dict[str, float | int | str]:
    if content_type not in ALLOWED_MIME:
        raise HTTPException(status_code=415, detail="Only JPEG, PNG, and WEBP palm/face images are supported")
    try:
        image = Image.open(io.BytesIO(content)).convert("RGB")
        image.verify()
        image = Image.open(io.BytesIO(content)).convert("RGB")
    except Exception as exc:
        raise HTTPException(status_code=422, detail="The uploaded file is not a valid image") from exc
    if image.width < 480 or image.height < 480:
        raise HTTPException(status_code=422, detail="Use a clear image of at least 480 × 480 pixels")
    stats = ImageStat.Stat(image.resize((96, 96)))
    brightness = sum(stats.mean) / 3
    contrast = sum(stats.var) / 3
    if brightness < 25 or brightness > 238 or contrast < 90:
        raise HTTPException(status_code=422, detail="Photo quality is too low; use evenly lit, sharp image with a plain background")
    return {"width": image.width, "height": image.height, "brightness": round(brightness, 1), "contrast": round(contrast, 1)}

async def interpret_symbolic_image(content: bytes, content_type: str, subject: str, settings: Settings) -> dict:
    quality = inspect_image(content, content_type)
    if not settings.vision_llm_base_url or not settings.vision_llm_model:
        raise HTTPException(status_code=503, detail="Vision AI is not configured. Add a local Qwen-VL/LLaVA compatible endpoint before enabling visual readings.")
    encoded = base64.b64encode(content).decode("ascii")
    headers = {"Content-Type": "application/json"}
    if settings.vision_llm_api_key:
        headers["Authorization"] = f"Bearer {settings.vision_llm_api_key}"
    payload = {"model": settings.vision_llm_model, "messages": [{"role": "system", "content": VISUAL_CONSULTATION_SYSTEM_PROMPT}, {"role": "user", "content": [{"type": "text", "text": visual_consultation_prompt(subject)}, {"type": "image_url", "image_url": {"url": f"data:{content_type};base64,{encoded}"}}]}], "temperature": 0.25, "max_tokens": 450}
    try:
        async with httpx.AsyncClient(timeout=75) as client:
            response = await client.post(f"{settings.vision_llm_base_url.rstrip('/')}/chat/completions", headers=headers, json=payload)
            response.raise_for_status()
            message = response.json()["choices"][0]["message"]["content"]
    except (httpx.HTTPError, KeyError, IndexError) as exc:
        raise HTTPException(status_code=502, detail="Local Vision AI did not return a usable reading") from exc
    return {"quality": quality, "interpretation": message, "raw_image_retained": False}
