import hmac
from datetime import datetime
from fastapi import BackgroundTasks, FastAPI, File, Form, Header, HTTPException, Query, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse, StreamingResponse
from .advanced import gochar, gochar_dashboard, jaimini, kp_studio, kundli, matchmaking, muhurat, panchang, panchang_month, prashna, strengths, varshaphal, vimshottari_dasha
from .admin_access import dashboard_overview, decrypted_profiles_for_user, list_users, record_admin_action, require_admin
from .auth import (
    OAUTH_STATE_COOKIE,
    clear_oauth_state_cookie,
    clear_session_cookie,
    create_oauth_state,
    create_session,
    current_user,
    google_authorize_url,
    google_identity_from_code,
    revoke_current_session,
    set_oauth_state_cookie,
    set_session_cookie,
    upsert_google_user,
    validate_oauth_state,
    with_auth_result,
)
from .astro_chat import _consultation_response_language, answer_astro_question, prepare_astro_chat, stream_astro_answer
from .astrology import calculate_chart, calculate_multi_system
from .config import get_settings
from .feedback import create_forecast, dispatch_due_followups, record_feedback
from .locations import search_locations
from .nakshatra import nakshatra_studio
from .yoga import yoga_dosha_analyzer
from .privacy import create_upload_intent
from .knowledge_seed import (
    APPROVED_STARTER_KNOWLEDGE,
    STARTER_KNOWLEDGE_NAMESPACE,
    STARTER_KNOWLEDGE_VERSION,
)
from .rag import ingest_chunk, ingest_curated_records, retrieve
from .knowledge_library import begin_automatic_clean_review_and_index, begin_download, begin_english_ocr, extract_source, get_source, index_approved_chunks, list_sources, prepare_clean_review, register_brihat_jataka, register_brihat_samhita, register_jataka_chandrika, register_sarvartha_chintamani, register_source, render_source_page, review_chunk, run_automatic_index_job, run_download_job, run_english_ocr_job
from .quality_audit_upload import read_question_bank_upload, store_question_bank_pdf
from .reports import chart_report, premium_report
from .profile_storage import create_profile, delete_profile, ensure_profile_owner, import_profiles, list_profiles, update_profile
from .privacy_controls import delete_account_data, export_account_data
from .schemas import AccountDeletionRequest, AccountProfileImportRequest, AccountProfileInput, AstroChatRequest, AstroChatResponse, AstrocartographyRequest, CalendarMonthRequest, CalendarRequest, ChartRequest, ChartResponse, DashaRequest, FeedbackCreate, ForecastCreate, ForecastResponse, GocharDashboardRequest, JaiminiRequest, KPRequest, KnowledgeChunkCreate, KnowledgeChunkReviewRequest, KnowledgeSearch, KnowledgeSourceCreate, KundliRequest, MatchmakingRequest, MuhuratRequest, NakshatraRequest, NumerologyRequest, PrashnaRequest, PremiumReportRequest, ReportRequest, TimelineRequest, TransitRequest, UploadIntentRequest, VarshaphalRequest, YogaDoshaRequest
from .studios import astrocartography, numerology
from .timeline import dasha_gochar_timeline
from .vision import interpret_symbolic_image, visual_context_for_chart

settings = get_settings()
app = FastAPI(title=settings.app_name, version=settings.engine_version, docs_url="/docs")
app.state.settings = settings
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True, allow_methods=["GET", "POST", "PUT", "DELETE"], allow_headers=["Authorization", "Content-Type"])

@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "engine_version": settings.engine_version}


@app.get("/v1/auth/config")
def auth_config() -> dict:
    """Public capability flag; provider secrets never leave the server."""
    return {"google_enabled": settings.google_auth_configured, "provider": "google"}


@app.get("/v1/auth/google/start")
def google_auth_start(return_to: str = "/workspace") -> RedirectResponse:
    state = create_oauth_state(return_to, settings)
    response = RedirectResponse(google_authorize_url(state, settings), status_code=302)
    set_oauth_state_cookie(response, state, settings)
    return response


@app.get("/v1/auth/google/callback")
async def google_auth_callback(request: Request, code: str | None = None, state: str | None = None, error: str | None = None) -> RedirectResponse:
    saved_state = request.cookies.get(OAUTH_STATE_COOKIE)
    verified = validate_oauth_state(state, settings)
    if not verified or not saved_state or not hmac.compare_digest(saved_state, state or ""):
        response = RedirectResponse("/workspace?auth_error=invalid_state", status_code=302)
        clear_oauth_state_cookie(response, settings)
        return response
    return_to = verified["return_to"]
    if error or not code:
        response = RedirectResponse(with_auth_result(return_to, "auth_error", "google_cancelled"), status_code=302)
        clear_oauth_state_cookie(response, settings)
        return response
    try:
        identity = await google_identity_from_code(code, settings)
        user = upsert_google_user(identity)
        raw_session = create_session(user.id, settings)
    except HTTPException:
        response = RedirectResponse(with_auth_result(return_to, "auth_error", "google_verification_failed"), status_code=302)
        clear_oauth_state_cookie(response, settings)
        return response
    response = RedirectResponse(with_auth_result(return_to, "auth", "google"), status_code=302)
    clear_oauth_state_cookie(response, settings)
    set_session_cookie(response, raw_session, settings)
    return response


@app.get("/v1/auth/me")
def auth_me(request: Request) -> dict:
    user = current_user(request)
    if user:
        # The API endpoints independently enforce this allow-list.  This is
        # only a small convenience flag for the current account's navigation.
        user = {**user, "is_admin": settings.is_admin_email(user.get("email"))}
    return {"authenticated": bool(user), "user": user}


@app.post("/v1/auth/logout")
def auth_logout(request: Request) -> JSONResponse:
    revoke_current_session(request)
    response = JSONResponse({"authenticated": False})
    clear_session_cookie(response, settings)
    return response


@app.get("/v1/account/export")
def account_export(request: Request) -> JSONResponse:
    """Download a portable copy of the authenticated account's saved data."""
    payload = export_account_data(account_user_id(request), settings)
    export_date = datetime.now().strftime("%Y%m%d")
    return JSONResponse(
        payload,
        headers={
            "Cache-Control": "no-store, private",
            "Content-Disposition": f'attachment; filename="veda-account-export-{export_date}.json"',
        },
    )


@app.delete("/v1/account")
def account_delete(request: Request, payload: AccountDeletionRequest) -> JSONResponse:
    """Irreversibly remove the caller's account-owned server data."""
    delete_account_data(account_user_id(request), payload.email)
    response = JSONResponse({"deleted": True})
    clear_session_cookie(response, settings)
    return response


def account_user_id(request: Request) -> str:
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Sign in with Google before managing profiles")
    return str(user["id"])


@app.get("/v1/admin/overview")
def admin_overview(request: Request, response: Response) -> dict:
    admin = require_admin(request, settings)
    response.headers["Cache-Control"] = "no-store, private"
    return {"admin": {"email": admin["email"], "name": admin["name"]}, **dashboard_overview(str(admin["id"]))}


@app.get("/v1/admin/users")
def admin_users(request: Request, response: Response, query: str = Query(default="", max_length=120)) -> dict:
    admin = require_admin(request, settings)
    response.headers["Cache-Control"] = "no-store, private"
    return {"users": list_users(str(admin["id"]), query=query)}


@app.get("/v1/admin/knowledge/sources")
def admin_knowledge_sources(request: Request, response: Response) -> dict:
    admin = require_admin(request, settings)
    response.headers["Cache-Control"] = "no-store, private"
    record_admin_action(str(admin["id"]), "knowledge_sources_viewed")
    return {"sources": list_sources()}


@app.post("/v1/admin/quality-audits/question-bank-pdf")
async def admin_upload_question_bank_pdf(request: Request, response: Response, pdf: UploadFile = File(...)) -> dict:
    """Save a validated 500-question evaluation fixture outside RAG."""
    admin = require_admin(request, settings)
    content = await read_question_bank_upload(pdf)
    result = store_question_bank_pdf(content, settings)
    response.headers["Cache-Control"] = "no-store, private"
    record_admin_action(str(admin["id"]), "quality_audit_question_bank_uploaded")
    return result


@app.get("/v1/admin/knowledge/sources/{source_id}")
def admin_knowledge_source(source_id: str, request: Request, response: Response) -> dict:
    admin = require_admin(request, settings)
    response.headers["Cache-Control"] = "no-store, private"
    record_admin_action(str(admin["id"]), "knowledge_source_reviewed")
    return get_source(source_id)


@app.get("/v1/admin/knowledge/sources/{source_id}/pages/{page_number}/preview")
def admin_knowledge_source_page_preview(source_id: str, page_number: int, request: Request) -> Response:
    admin = require_admin(request, settings)
    image = render_source_page(source_id, page_number, settings)
    record_admin_action(str(admin["id"]), "knowledge_source_page_previewed")
    return Response(content=image, media_type="image/png", headers={"Cache-Control": "no-store, private"})


@app.post("/v1/admin/knowledge/sources", status_code=201)
def admin_register_knowledge_source(payload: KnowledgeSourceCreate, request: Request) -> dict:
    admin = require_admin(request, settings)
    if payload.source_type == "public_domain" and payload.license_status != "public_domain_verified":
        raise HTTPException(status_code=422, detail="Public-domain sources must have verified public-domain status")
    result = register_source(payload.model_dump())
    record_admin_action(str(admin["id"]), "knowledge_source_registered")
    return result


@app.post("/v1/admin/knowledge/sources/approved/brihat-jataka")
def admin_register_brihat_jataka(request: Request) -> dict:
    admin = require_admin(request, settings)
    result = register_brihat_jataka()
    record_admin_action(str(admin["id"]), "brihat_jataka_source_registered")
    return result


@app.post("/v1/admin/knowledge/sources/approved/brihat-samhita")
def admin_register_brihat_samhita(request: Request) -> dict:
    admin = require_admin(request, settings)
    result = register_brihat_samhita()
    record_admin_action(str(admin["id"]), "brihat_samhita_source_registered")
    return result


@app.post("/v1/admin/knowledge/sources/approved/jataka-chandrika")
def admin_register_jataka_chandrika(request: Request) -> dict:
    admin = require_admin(request, settings)
    result = register_jataka_chandrika()
    record_admin_action(str(admin["id"]), "jataka_chandrika_source_registered")
    return result


@app.post("/v1/admin/knowledge/sources/approved/sarvartha-chintamani")
def admin_register_sarvartha_chintamani(request: Request) -> dict:
    admin = require_admin(request, settings)
    result = register_sarvartha_chintamani()
    record_admin_action(str(admin["id"]), "sarvartha_chintamani_source_registered")
    return result


@app.post("/v1/admin/knowledge/sources/{source_id}/download")
def admin_download_knowledge_source(source_id: str, request: Request, background_tasks: BackgroundTasks) -> dict:
    admin = require_admin(request, settings)
    result = begin_download(source_id)
    background_tasks.add_task(run_download_job, source_id, settings)
    record_admin_action(str(admin["id"]), "knowledge_source_download_started")
    return result


@app.post("/v1/admin/knowledge/sources/{source_id}/extract")
def admin_extract_knowledge_source(source_id: str, request: Request) -> dict:
    admin = require_admin(request, settings)
    result = extract_source(source_id, settings)
    record_admin_action(str(admin["id"]), "knowledge_source_extracted")
    return result


@app.post("/v1/admin/knowledge/sources/{source_id}/prepare-clean-review")
def admin_prepare_clean_knowledge_review(source_id: str, request: Request) -> dict:
    admin = require_admin(request, settings)
    result = prepare_clean_review(source_id)
    record_admin_action(str(admin["id"]), "knowledge_source_clean_review_prepared")
    return result


@app.post("/v1/admin/knowledge/sources/{source_id}/automatic-review-index")
def admin_automatic_review_and_index(source_id: str, request: Request, background_tasks: BackgroundTasks) -> dict:
    admin = require_admin(request, settings)
    reviewer = str(admin.get("name") or admin.get("email") or "VEDA Astro automated review")
    result = begin_automatic_clean_review_and_index(source_id, reviewer)
    background_tasks.add_task(run_automatic_index_job, source_id, settings, reviewer)
    record_admin_action(str(admin["id"]), "knowledge_source_automatic_review_started")
    return result


@app.post("/v1/admin/knowledge/sources/{source_id}/ocr/english")
def admin_ocr_knowledge_source(source_id: str, request: Request, background_tasks: BackgroundTasks) -> dict:
    admin = require_admin(request, settings)
    result = begin_english_ocr(source_id, settings)
    background_tasks.add_task(run_english_ocr_job, source_id, settings)
    record_admin_action(str(admin["id"]), "knowledge_source_english_ocr_started")
    return result


@app.patch("/v1/admin/knowledge/sources/{source_id}/chunks/{chunk_id}")
def admin_review_knowledge_chunk(source_id: str, chunk_id: str, payload: KnowledgeChunkReviewRequest, request: Request) -> dict:
    admin = require_admin(request, settings)
    result = review_chunk(source_id, chunk_id, payload.model_dump())
    record_admin_action(str(admin["id"]), f"knowledge_chunk_{payload.status}")
    return result


@app.post("/v1/admin/knowledge/sources/{source_id}/index")
async def admin_index_knowledge_source(source_id: str, request: Request, reviewer: str = Query(min_length=2, max_length=200)) -> dict:
    admin = require_admin(request, settings)
    result = await index_approved_chunks(source_id, settings, reviewer)
    record_admin_action(str(admin["id"]), "knowledge_source_indexed")
    return result


@app.get("/v1/admin/users/{user_id}/profiles")
def admin_user_profiles(user_id: str, request: Request, response: Response) -> dict:
    admin = require_admin(request, settings)
    response.headers["Cache-Control"] = "no-store, private"
    return decrypted_profiles_for_user(str(admin["id"]), user_id, settings)


@app.get("/v1/profiles")
def account_profiles(request: Request) -> dict:
    return {"profiles": list_profiles(account_user_id(request), settings)}


@app.post("/v1/profiles", status_code=201)
def add_account_profile(request: Request, profile: AccountProfileInput) -> dict:
    return {"profile": create_profile(account_user_id(request), profile, settings)}


@app.put("/v1/profiles/{profile_id}")
def edit_account_profile(profile_id: str, request: Request, profile: AccountProfileInput) -> dict:
    return {"profile": update_profile(account_user_id(request), profile_id, profile, settings)}


@app.delete("/v1/profiles/{profile_id}")
def remove_account_profile(profile_id: str, request: Request) -> Response:
    delete_profile(account_user_id(request), profile_id)
    return Response(status_code=204)


@app.post("/v1/profiles/import")
def import_browser_profiles(request: Request, payload: AccountProfileImportRequest) -> dict:
    profiles = import_profiles(account_user_id(request), payload.profiles, settings)
    return {"imported": len(profiles), "profiles": profiles}

@app.get("/v1/locations/search")
async def find_locations(query: str = Query(min_length=2, max_length=120)) -> dict:
    cleaned_query = query.strip()
    if len(cleaned_query) < 2:
        raise HTTPException(status_code=422, detail="Location search needs at least 2 characters")
    try:
        return {"results": await search_locations(cleaned_query)}
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

@app.post("/v1/charts/calculate", response_model=ChartResponse)
def calculate(request: ChartRequest) -> ChartResponse:
    try:
        return calculate_chart(request, settings)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post("/v1/charts/multi")
def calculate_all_systems(request: ChartRequest) -> dict:
    try:
        return calculate_multi_system(request, settings)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post("/v1/nakshatra/analyse")
def analyse_nakshatra(request: NakshatraRequest) -> dict:
    return nakshatra_studio(request, settings)

@app.post("/v1/yoga-dosha/analyse")
def analyse_yoga_dosha(request: YogaDoshaRequest) -> dict:
    return yoga_dosha_analyzer(request, settings)

@app.post("/v1/numerology/analyse")
def analyse_numerology(request: NumerologyRequest) -> dict:
    return numerology(request)

@app.post("/v1/astrocartography/map")
def create_astrocartography_map(request: AstrocartographyRequest) -> dict:
    try:
        return astrocartography(request, settings)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post("/v1/dasha/vimshottari")
def calculate_vimshottari_dasha(request: DashaRequest) -> dict:
    try:
        return vimshottari_dasha(request, settings)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post("/v1/jaimini/analyse")
def analyse_jaimini(request: JaiminiRequest) -> dict:
    try:
        return jaimini(request, settings)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post("/v1/kp/analyse")
def analyse_kp(request: KPRequest) -> dict:
    try:
        return kp_studio(request, settings)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post("/v1/varshaphal/analyse")
def analyse_varshaphal(request: VarshaphalRequest) -> dict:
    try:
        return varshaphal(request, settings)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post("/v1/kundli/interactive")
def interactive_kundli(request: KundliRequest) -> dict:
    try:
        return kundli(request, settings)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post("/v1/matchmaking/analyse")
def analyse_matchmaking(request: MatchmakingRequest) -> dict:
    try:
        return matchmaking(request, settings)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post("/v1/calendar/panchang")
def daily_panchang(request: CalendarRequest) -> dict:
    try:
        return panchang(request)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post("/v1/calendar/month")
def monthly_panchang(request: CalendarMonthRequest) -> dict:
    try:
        return panchang_month(request)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post("/v1/muhurat/plan")
def plan_muhurat(request: MuhuratRequest) -> dict:
    try:
        return muhurat(request)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post("/v1/gochar/live")
def live_gochar(request: TransitRequest) -> dict:
    try:
        return gochar(request, settings)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post("/v1/gochar/dashboard")
def personal_gochar_dashboard(request: GocharDashboardRequest) -> dict:
    try:
        return gochar_dashboard(request, settings)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post("/v1/timeline/dasha-gochar")
def dasha_gochar_event_timeline(request: TimelineRequest) -> dict:
    try:
        return dasha_gochar_timeline(request, settings)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post("/v1/strengths/calculate")
def calculate_strengths(request: ChartRequest) -> dict:
    try:
        return strengths(request, settings)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post("/v1/prashna/calculate")
def calculate_prashna(request: PrashnaRequest) -> dict:
    try:
        return prashna(request, settings)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post("/v1/reports/chart.pdf")
def download_chart_report(request: ReportRequest) -> StreamingResponse:
    try:
        report = chart_report(request, settings)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return StreamingResponse(iter([report]), media_type="application/pdf", headers={"Content-Disposition": "attachment; filename=advance-astro-chart.pdf"})

@app.post("/v1/reports/premium.pdf")
def download_premium_report(request: PremiumReportRequest) -> StreamingResponse:
    try:
        report = premium_report(request, settings)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return StreamingResponse(iter([report]), media_type="application/pdf", headers={"Content-Disposition": "attachment; filename=veda-os-premium-report.pdf"})

@app.post("/v1/uploads/intents")
def upload_intent(request: UploadIntentRequest) -> dict:
    return create_upload_intent(request.purpose, request.consent_visual_analysis, request.retention, settings)

@app.post("/v1/visual-readings")
async def visual_reading(
    image: UploadFile = File(...),
    subject: str = Form(..., pattern="^(palm|face|auto)$"),
    consent_visual_analysis: bool = Form(...),
    question: str | None = Form(default=None),
    profile_name: str | None = Form(default=None),
    relationship: str | None = Form(default=None),
    birth_datetime: datetime | None = Form(default=None),
    timezone: str | None = Form(default=None),
    latitude: float | None = Form(default=None),
    longitude: float | None = Form(default=None),
) -> dict:
    """Runs a local vision model; raw images are never written to disk in this MVP."""
    if not consent_visual_analysis:
        raise HTTPException(status_code=422, detail="Explicit consent is required for visual analysis")
    content = await image.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="Image exceeds 10 MB limit")
    result = await interpret_symbolic_image(content, image.content_type or "", subject, settings)
    question = (question or "").strip()
    chart_fields = (profile_name, relationship, birth_datetime, timezone, latitude, longitude)
    response = {"subject": subject, **result, "notice": "Visual symbolism is optional spiritual guidance; it is not identity, medical, personality, or future verification."}
    if not question:
        return response
    if not all(field is not None and field != "" for field in chart_fields):
        raise HTTPException(status_code=422, detail="Select a complete birth profile before asking a personal visual-guidance question")
    chart_request = AstroChatRequest(
        question=question,
        profile_name=profile_name,
        relationship=relationship,
        birth_datetime=birth_datetime,
        timezone=timezone,
        latitude=latitude,
        longitude=longitude,
        history=[{"role": "assistant", "content": visual_context_for_chart(subject, result["interpretation"])}],
    )
    consultation = await answer_astro_question(chart_request, settings)
    response["profile_consultation"] = consultation["answer"]
    response["sources"] = consultation["sources"]
    response["rag_used"] = consultation["rag_used"]
    return response

@app.post("/v1/forecasts", response_model=ForecastResponse)
def add_forecast(request: ForecastCreate) -> ForecastResponse:
    forecast = create_forecast(request.profile_reference, request.prediction, request.rule_key, request.due_at, request.contact_address)
    return ForecastResponse.model_validate(forecast)

@app.post("/v1/forecasts/{forecast_id}/feedback", response_model=ForecastResponse)
def forecast_feedback(forecast_id: str, request: FeedbackCreate) -> ForecastResponse:
    return ForecastResponse.model_validate(record_feedback(forecast_id, request.outcome))

@app.post("/v1/feedback/followups/dispatch")
async def send_followups(x_internal_token: str | None = Header(default=None)) -> dict:
    if not settings.feedback_worker_secret or x_internal_token != settings.feedback_worker_secret:
        raise HTTPException(status_code=401, detail="Invalid internal worker token")
    return {"sent": await dispatch_due_followups(settings)}

@app.post("/v1/knowledge/chunks")
async def add_knowledge_chunk(request: KnowledgeChunkCreate, x_knowledge_secret: str | None = Header(default=None)) -> dict:
    if not settings.knowledge_admin_secret or x_knowledge_secret != settings.knowledge_admin_secret:
        raise HTTPException(status_code=401, detail="Invalid knowledge ingestion secret")
    citation = request.citation.model_dump(mode="json") if request.citation else None
    try:
        identifier = await ingest_chunk(
            request.text,
            request.source,
            request.section,
            settings,
            topic=request.topic,
            language=request.language,
            source_url=request.source_url,
            editorial_status=request.editorial_status,
            citation=citation,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"id": identifier}

@app.post("/v1/knowledge/seed")
async def seed_approved_knowledge(x_knowledge_secret: str | None = Header(default=None)) -> dict:
    """Upsert the app's original, reviewed starter corpus without duplicating records."""
    if not settings.knowledge_admin_secret or x_knowledge_secret != settings.knowledge_admin_secret:
        raise HTTPException(status_code=401, detail="Invalid knowledge ingestion secret")
    identifiers = await ingest_curated_records(
        APPROVED_STARTER_KNOWLEDGE,
        settings,
        STARTER_KNOWLEDGE_NAMESPACE,
    )
    return {"version": STARTER_KNOWLEDGE_VERSION, "upserted": len(identifiers), "ids": identifiers}

@app.post("/v1/knowledge/search")
async def search_knowledge(request: KnowledgeSearch) -> dict:
    return {"matches": await retrieve(request.query, request.limit, settings)}

@app.post("/v1/astro/chat", response_model=AstroChatResponse)
async def astro_chat(request: AstroChatRequest, http_request: Request) -> AstroChatResponse:
    """Answer from the private local LLM using calculated chart facts and optional RAG."""
    try:
        if request.profile_reference:
            ensure_profile_owner(account_user_id(http_request), request.profile_reference)
        return AstroChatResponse(**await answer_astro_question(request, settings))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post("/v1/astro/chat/stream")
async def astro_chat_stream(request: AstroChatRequest, http_request: Request) -> StreamingResponse:
    """Stream a local vLLM answer so the chat starts rendering immediately."""
    try:
        if request.profile_reference:
            ensure_profile_owner(account_user_id(http_request), request.profile_reference)
        messages, sources, timing_addendum, calculation_summary, direct_answer, fallback_answer = await prepare_astro_chat(request, settings)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    consultation_language = _consultation_response_language(request.question)
    is_hindi_request = consultation_language.startswith("Hindi")
    return StreamingResponse(
        stream_astro_answer(
            messages,
            sources,
            settings,
            normalize_hindi=is_hindi_request,
            require_english=consultation_language == "English",
            timing_addendum=timing_addendum,
            calculation_summary=calculation_summary,
            direct_answer=direct_answer,
            fallback_answer=fallback_answer,
            question=request.question,
            response_language=consultation_language,
        ),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )

