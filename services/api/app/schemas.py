from datetime import date, datetime
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from pydantic import BaseModel, Field, field_validator, model_validator

class ChartRequest(BaseModel):
    birth_datetime: datetime
    timezone: str = Field(min_length=3, max_length=64)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    ayanamsa: Literal["lahiri"] = "lahiri"

    @field_validator("birth_datetime")
    @classmethod
    def require_naive_local_time(cls, value: datetime) -> datetime:
        if value.tzinfo is not None:
            raise ValueError("birth_datetime must be local time without an offset; send timezone separately")
        return value

    @model_validator(mode="after")
    def validate_birth_context(self) -> "ChartRequest":
        """Reject impossible profile inputs before any chart or transit calculation."""
        try:
            zone = ZoneInfo(self.timezone)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("timezone must be a valid IANA zone, e.g. Asia/Kolkata") from exc
        local_now = datetime.now(zone).replace(tzinfo=None)
        if self.birth_datetime > local_now:
            raise ValueError("birth_datetime cannot be in the future")
        return self

class Planet(BaseModel):
    name: str
    longitude: float
    sign: str
    nakshatra: str

class Provenance(BaseModel):
    engine_version: str
    ephemeris_version: str
    ayanamsa: str
    timezone: str
    utc_iso: str

class ChartResponse(BaseModel):
    ascendant: Planet
    planets: list[Planet]
    provenance: Provenance

class UploadIntentRequest(BaseModel):
    purpose: Literal["palm", "face"]
    consent_visual_analysis: bool
    retention: Literal["delete_after_analysis", "one_hour"] = "delete_after_analysis"

class ForecastCreate(BaseModel):
    profile_reference: str = Field(min_length=3, max_length=128)
    prediction: str = Field(min_length=12, max_length=2000)
    rule_key: str = Field(min_length=3, max_length=160)
    due_at: datetime
    contact_address: str | None = Field(default=None, max_length=255)

class FeedbackCreate(BaseModel):
    outcome: Literal["yes", "no", "unsure"]

class ForecastResponse(BaseModel):
    id: str
    profile_reference: str
    prediction: str
    rule_key: str
    due_at: datetime
    status: str
    outcome: str | None
    model_config = {"from_attributes": True}

class KnowledgeChunkCreate(BaseModel):
    text: str = Field(min_length=30, max_length=12000)
    source: str = Field(min_length=2, max_length=300)
    section: str | None = Field(default=None, max_length=300)
    topic: str | None = Field(default=None, max_length=100)
    language: Literal["hi", "en", "bilingual"] = "bilingual"
    source_url: str | None = Field(default=None, max_length=1000)
    editorial_status: Literal["approved", "draft"] = "approved"
    citation: "KnowledgeCitationCreate | None" = None


class KnowledgeCitationCreate(BaseModel):
    """Provenance supplied with an editorial RAG chunk.

    External source fields can be partial while a chunk is a draft.  The
    ingestion boundary performs the stricter approval validation before any
    approved material becomes retrievable.
    """

    metadata_version: Literal["veda-citation-v1"] = "veda-citation-v1"
    source_type: Literal["original_editorial", "public_domain", "licensed", "permission_granted"]
    license_status: Literal["original", "public_domain_verified", "licensed", "permission_granted", "unknown"]
    work_title: str = Field(min_length=2, max_length=300)
    author_or_editor: str | None = Field(default=None, max_length=300)
    edition: str | None = Field(default=None, max_length=160)
    translator: str | None = Field(default=None, max_length=300)
    publication_year: int | None = Field(default=None, ge=1, le=3000)
    chapter: str | None = Field(default=None, max_length=300)
    page_start: int | None = Field(default=None, ge=1)
    page_end: int | None = Field(default=None, ge=1)
    source_url: str | None = Field(default=None, max_length=1000)
    license_reference: str | None = Field(default=None, max_length=1000)
    reviewer: str | None = Field(default=None, max_length=200)
    reviewed_on: date | None = None
    approval_status: Literal["approved", "draft"] = "draft"

    @model_validator(mode="after")
    def page_range_is_ordered(self) -> "KnowledgeCitationCreate":
        if self.page_start is not None and self.page_end is not None and self.page_end < self.page_start:
            raise ValueError("page_end cannot precede page_start")
        return self

class KnowledgeSearch(BaseModel):
    query: str = Field(min_length=3, max_length=1000)
    limit: int = Field(default=5, ge=1, le=10)


class KnowledgeSourceCreate(BaseModel):
    """Admin-only registration for a source whose reuse rights are known."""

    slug: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{1,118}$")
    work_title: str = Field(min_length=2, max_length=300)
    author_or_editor: str = Field(min_length=2, max_length=300)
    translator: str | None = Field(default=None, max_length=300)
    edition: str = Field(min_length=2, max_length=180)
    publication_year: int | None = Field(default=None, ge=1, le=3000)
    text_language: Literal["en", "sa", "mr", "hi", "mixed"]
    source_type: Literal["public_domain", "licensed", "permission_granted"]
    license_status: Literal["public_domain_verified", "licensed", "permission_granted"]
    source_url: str = Field(min_length=10, max_length=1000)
    download_url: str = Field(min_length=10, max_length=1000)
    license_reference: str = Field(min_length=10, max_length=1000)


class KnowledgeChunkReviewRequest(BaseModel):
    status: Literal["draft", "approved", "rejected"] = "draft"
    reviewer: str = Field(min_length=2, max_length=200)
    text: str | None = Field(default=None, min_length=30, max_length=20_000)
    chapter: str | None = Field(default=None, max_length=300)
    topic: str | None = Field(default=None, max_length=100)
    notes: str | None = Field(default=None, max_length=2_000)
    notes: str | None = Field(default=None, max_length=4000)


class AstroChatHistoryMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=1500)


class AstroChatRequest(ChartRequest):
    question: str = Field(min_length=2, max_length=1200)
    profile_reference: str | None = Field(default=None, min_length=3, max_length=128)
    profile_name: str = Field(default="this profile", min_length=1, max_length=80)
    relationship: str = Field(default="Profile", min_length=1, max_length=60)
    marital_status: Literal["unknown", "single", "engaged", "married", "separated", "divorced", "widowed"] = "unknown"
    children_status: Literal["unknown", "no_children", "has_children", "expecting"] = "unknown"
    history: list[AstroChatHistoryMessage] = Field(default_factory=list, max_length=8)


class AstroChatResponse(BaseModel):
    answer: str
    sources: list[str] = Field(default_factory=list)
    rag_used: bool = False


class AccountProfileInput(ChartRequest):
    name: str = Field(min_length=1, max_length=80)
    relationship: str = Field(default="Self", min_length=1, max_length=60)
    place: str | None = Field(default=None, max_length=180)
    marital_status: Literal["unknown", "single", "engaged", "married", "separated", "divorced", "widowed"] = "unknown"
    children_status: Literal["unknown", "no_children", "has_children", "expecting"] = "unknown"


class AccountProfileImportItem(AccountProfileInput):
    client_profile_id: str = Field(min_length=3, max_length=128)


class AccountProfileImportRequest(BaseModel):
    profiles: list[AccountProfileImportItem] = Field(min_length=1, max_length=50)


class AccountDeletionRequest(BaseModel):
    """Typed, account-bound confirmation for an irreversible deletion."""

    confirmation: Literal["DELETE"]
    email: str = Field(min_length=3, max_length=320)


class DashaRequest(ChartRequest):
    years: int = Field(default=20, ge=1, le=120)


class JaiminiRequest(ChartRequest):
    years: int = Field(default=72, ge=1, le=120)


class KPRequest(ChartRequest):
    event: Literal["marriage", "business", "children", "travel", "naming", "property_purchase", "education"] = "marriage"


class NumerologyRequest(ChartRequest):
    full_name: str = Field(default="Private profile", min_length=1, max_length=120)
    year: int | None = Field(default=None, ge=1900, le=2200)


class AstrocartographyRequest(ChartRequest):
    pass

class NakshatraRequest(ChartRequest):
    pass

class YogaDoshaRequest(ChartRequest):
    pass


class VarshaphalRequest(ChartRequest):
    year: int | None = Field(default=None, ge=1900, le=2200)


class CalendarRequest(BaseModel):
    date: date
    timezone: str = Field(min_length=3, max_length=64)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


_MUHURAT_EVENT_ALIASES = {
    "marriage": "marriage",
    "wedding": "marriage",
    "business": "business_launch",
    "business_launch": "business_launch",
    "business launch": "business_launch",
    "office_inauguration": "office_inauguration",
    "office inauguration": "office_inauguration",
    "office opening": "office_inauguration",
    "travel": "travel",
    "naming": "naming_ceremony",
    "naming_ceremony": "naming_ceremony",
    "naming ceremony": "naming_ceremony",
    "property_purchase": "property_purchase",
    "property purchase": "property_purchase",
    "griha_pravesh": "griha_pravesh",
    "housewarming": "griha_pravesh",
    "vehicle_purchase": "vehicle_purchase",
    "vehicle purchase": "vehicle_purchase",
}


def _normalise_muhurat_event(value: str) -> str:
    event = value.strip().casefold().replace("-", "_")
    normalised = _MUHURAT_EVENT_ALIASES.get(event)
    if normalised is None:
        supported = ", ".join(sorted(set(_MUHURAT_EVENT_ALIASES.values())))
        raise ValueError(f"event must be one of: {supported}")
    return normalised


class CalendarMonthRequest(BaseModel):
    month: date
    timezone: str = Field(min_length=3, max_length=64)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    event: str = "marriage"

    @field_validator("event")
    @classmethod
    def validate_event(cls, value: str) -> str:
        return _normalise_muhurat_event(value)

    @field_validator("month")
    @classmethod
    def require_month_start(cls, value: date) -> date:
        if value.day != 1:
            raise ValueError("month must be the first day of the month")
        return value


class MuhuratRequest(CalendarRequest):
    event: str
    end_date: date | None = None

    @field_validator("event")
    @classmethod
    def validate_event(cls, value: str) -> str:
        return _normalise_muhurat_event(value)

    @field_validator("end_date")
    @classmethod
    def range_is_limited(cls, value: date | None, info):
        start = info.data.get("date")
        if value and start and not start <= value <= start.fromordinal(start.toordinal() + 31):
            raise ValueError("end_date must be between date and 31 days after it")
        return value


class MatchmakingRequest(BaseModel):
    person_a: ChartRequest
    person_b: ChartRequest
    person_a_label: str = Field(default="Person A", min_length=1, max_length=80)
    person_b_label: str = Field(default="Person B", min_length=1, max_length=80)
    classical_scoring_order: Literal["person_a_as_groom", "person_b_as_groom"] = Field(
        default="person_a_as_groom",
        description="Declared direction only for traditional direction-dependent Ashtakoota tables; it is not an identity or suitability judgement.",
    )


class KundliRequest(ChartRequest):
    layout: Literal["north_indian", "south_indian"] = "north_indian"


class TransitRequest(ChartRequest):
    transit_datetime: datetime | None = None


class GocharDashboardRequest(TransitRequest):
    range_days: Literal[7, 30] = 7

class TimelineRequest(ChartRequest):
    range_days: Literal[7, 30] = 30


class PrashnaRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    question_datetime: datetime
    timezone: str = Field(min_length=3, max_length=64)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class ReportRequest(ChartRequest):
    report_title: str = Field(default="Advance Astro Chart Report", min_length=3, max_length=100)


class PremiumReportRequest(ChartRequest):
    report_title: str = Field(default="Private Astrology Report", min_length=3, max_length=100)
    profile_name: str = Field(default="Private profile", min_length=1, max_length=80)
    language: Literal["en", "hi"] = "en"
    gochar_range_days: Literal[7, 30] = 7
    varshaphal_year: int | None = Field(default=None, ge=1900, le=2200)

