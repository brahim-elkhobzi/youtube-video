from __future__ import annotations

from pydantic import BaseModel, Field

from storyvid.models import StageStatus, WordTiming


class PublicDomainFilm(BaseModel):
    archive_id: str  # archive.org identifier
    title: str
    year: int
    source_url: str  # archive.org item page, for auditability of the PD claim
    verification_note: str = ""  # e.g. "unrenewed copyright per Library of Congress renewal records"


class QuoteMatch(BaseModel):
    film_archive_id: str
    film_title: str
    film_year: int
    quote_text: str  # exact transcript text matched (ASR text, not ground truth - film has no script to trust)
    confidence: float  # fuzzy-match score in [0, 1]; "found" is not the same as "verified correct"
    start_sec: float  # absolute position in the source film
    end_sec: float
    word_timings: list[WordTiming] = Field(default_factory=list)  # relative to start_sec


class ClipPlanItem(BaseModel):
    match: QuoteMatch
    render_status: str = "pending"  # pending|done|failed - trim + caption burn-in
    titlecard_status: str = "pending"  # pending|done|failed - movie name/year card
    clip_path: str | None = None
    titlecard_path: str | None = None


class PhraseSegment(BaseModel):
    phrase: str
    items: list[ClipPlanItem] = Field(default_factory=list)  # up to clips_per_phrase distinct-film matches
    intro_status: str = "pending"  # pending|done|failed - card announcing this phrase, before its clips
    intro_path: str | None = None


class ShadowingPlan(BaseModel):
    seed: str = ""  # optional theme/topic hint used when auto-picking phrases
    requested_num_phrases: int
    clips_per_phrase: int
    segments: list[PhraseSegment] = Field(default_factory=list)  # may end with fewer than requested_num_phrases
    intro: StageStatus = Field(default_factory=StageStatus)
    outro: StageStatus = Field(default_factory=StageStatus)
    assembly: StageStatus = Field(default_factory=StageStatus)
    final_video_path: str | None = None


class RepeatClip(BaseModel):
    speed: float  # e.g. 0.75 for a slow pass, 1.0 for normal
    status: str = "pending"  # pending|done|failed
    clip_path: str | None = None


class ScenePhraseItem(BaseModel):
    match: QuoteMatch  # one line of dialogue within the chosen scene window (not a cross-film search hit)
    repeats: list[RepeatClip] = Field(default_factory=list)  # one entry per plan.speeds, in order
    usage_status: str = "pending"  # pending|done|failed - LLM-generated "when to use this" note; best-effort
    usage_note: str | None = None
    stress_status: str = "pending"  # pending|done|failed - stress/rhythm explanation card, shown after the clips
    stress_path: str | None = None


class ScenePlan(BaseModel):
    film_archive_id: str
    film_title: str
    film_year: int
    window_start_sec: float
    window_end_sec: float
    speeds: list[float]  # e.g. [0.75, 0.75, 1.0] - one speed per repeat, in playback order
    phrases: list[ScenePhraseItem] = Field(default_factory=list)
    intro: StageStatus = Field(default_factory=StageStatus)
    movie_card: StageStatus = Field(default_factory=StageStatus)
    outro: StageStatus = Field(default_factory=StageStatus)
    assembly: StageStatus = Field(default_factory=StageStatus)
    final_video_path: str | None = None
    upload: StageStatus = Field(default_factory=StageStatus)
    youtube_video_id: str | None = None
    youtube_url: str | None = None


class RepeatPhraseItem(BaseModel):
    match: QuoteMatch  # one line picked from anywhere in the film (not confined to one window)
    repeats: list[RepeatClip] = Field(default_factory=list)  # one entry per plan.speeds, in order


class RepeatPlan(BaseModel):
    film_archive_id: str
    film_title: str
    film_year: int
    speeds: list[float]  # e.g. [0.75, 0.75, 1.0] - one speed per repeat, in playback order
    phrases: list[RepeatPhraseItem] = Field(default_factory=list)
    intro: StageStatus = Field(default_factory=StageStatus)
    movie_card: StageStatus = Field(default_factory=StageStatus)
    outro: StageStatus = Field(default_factory=StageStatus)
    assembly: StageStatus = Field(default_factory=StageStatus)
    final_video_path: str | None = None
