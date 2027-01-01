"""The LLM's structured-output contract.

This is *only* the classification fields Claude produces — deliberately
separate from :class:`~jmi_core.schema.enrichment.JobEnrichment`, which adds
lineage/cost metadata the model must not invent. The classifier wraps an
``LLMJobClassification`` into a full ``JobEnrichment`` after the call.

Enums and the visa value object are reused from ``jmi_core`` so the prompt, the
warehouse, and the marts all speak the same vocabulary.
"""

from __future__ import annotations

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)

from jmi_core.logging import get_logger
from jmi_core.schema import (
    EmploymentType,
    RemotePolicy,
    Seniority,
    VisaSponsorship,
)

log = get_logger(__name__)


class LLMJobClassification(BaseModel):
    """What Claude returns for one job posting (validated via structured output)."""

    model_config = ConfigDict(extra="forbid")

    normalized_role: str | None = Field(
        None, description="Canonical role title, e.g. 'Analytics Engineer'"
    )
    role_family: str | None = Field(
        None, description="Broad family, e.g. 'Data Engineering' / 'Data Science'"
    )
    seniority: Seniority = Seniority.UNKNOWN
    employment_type: EmploymentType = EmploymentType.UNKNOWN
    remote_policy: RemotePolicy = RemotePolicy.UNKNOWN
    required_skills: list[str] = Field(
        default_factory=list, description="Skills the candidate must have or will work with"
    )
    nice_to_have_skills: list[str] = Field(
        default_factory=list, description="Skills the posting calls a plus"
    )

    visa: VisaSponsorship

    required_languages: list[str] | None = Field(
        None, description="ISO 639-1 codes of every language the job cannot be done without"
    )
    relocation_support: bool | None = Field(
        None, description="True if relocation assistance is mentioned (distinct from visa)"
    )
    enrichment_confidence: float | None = Field(
        None, ge=0.0, le=1.0, description="Overall confidence in this classification"
    )

    # Not asked for since enrich/v3: worked out from the answers above. Asking for
    # both let the model say "Dutch is required" and "English is enough" at once,
    # which it did in 257 answers. Still fields, so answers recorded with an older
    # prompt can be read.
    technologies: list[str] = Field(default_factory=list)
    requires_local_language: bool | None = None
    working_languages: list[str] | None = None
    english_sufficient: bool | None = None

    @field_validator("required_skills", "nice_to_have_skills", mode="before")
    @classmethod
    def _null_is_none(cls, value: object) -> object:
        """A null list is an empty one. Rejecting it would cost all ten postings."""
        return [] if value is None else value

    @field_validator("seniority", mode="before")
    @classmethod
    def _staff_is_principal(cls, value: object) -> object:
        """The model copies "staff" from the title. Ours is one level for both."""
        if isinstance(value, str) and value.strip().lower() == "staff":
            return Seniority.PRINCIPAL
        return value

    @field_validator("required_languages")
    @classmethod
    def _plain_codes(cls, value: list[str] | None) -> list[str] | None:
        """British English ("en-GB") is English, and a blank is not a language."""
        codes = [x.strip().lower().replace("_", "-").split("-")[0] for x in value or []]
        return list(dict.fromkeys(c for c in codes if c)) or None

    @model_validator(mode="after")
    def _derive(self) -> LLMJobClassification:
        # The stronger claim wins when the model puts a skill in both lists.
        required = {s.strip().lower() for s in self.required_skills}
        if self.nice_to_have_skills:
            self.nice_to_have_skills = [
                s for s in self.nice_to_have_skills if s.strip().lower() not in required
            ]
        # A field that was answered, even with nothing, decides what follows from
        # it, whatever the model also wrote in the older fields.
        if self.model_fields_set & {"required_skills", "nice_to_have_skills"}:
            named = [s.strip().lower() for s in self.required_skills + self.nice_to_have_skills]
            self.technologies = list(dict.fromkeys(s for s in named if s))
        if "required_languages" in self.model_fields_set:
            codes = self.required_languages
            local = any(x != "en" for x in codes) if codes else None
            self.working_languages = codes
            self.requires_local_language = local
            self.english_sufficient = None if local is None else not local
        return self


class LLMBatchItem(BaseModel):
    """One posting's classification inside a batched response.

    ``index`` is what makes batching safe. Without it a response is just an
    array and the only way to attach each result to its posting is to trust the
    order — so a model that dropped one posting, or emitted them in a different
    order, would silently write every classification onto the wrong job. The
    index is echoed back and verified instead.
    """

    model_config = ConfigDict(extra="forbid")

    index: int = Field(ge=1, description="1-based position of the posting in the request")
    classification: LLMJobClassification


class LLMBatchClassification(BaseModel):
    """Several postings classified in a single request.

    The free-tier quota that caps this pipeline is counted in *requests*, not
    tokens: 20 per day, per model. One posting per request therefore wastes
    almost the whole budget on round trips. Ten postings per request is the same
    20 requests and ten times the coverage.
    """

    model_config = ConfigDict(extra="forbid")

    results: list[LLMBatchItem] = Field(default_factory=list)

    @field_validator("results", mode="before")
    @classmethod
    def _keep_the_valid_ones(cls, value: object) -> object:
        """One answer outside the contract costs its own posting, not all ten.

        Its posting stays pending, as if the model had left it out. If no answer
        is valid the response is a failure, so the circuit breaker still counts it.
        """
        if not isinstance(value, list) or not value:
            return value
        kept: list[LLMBatchItem] = []
        for item in value:
            try:
                kept.append(LLMBatchItem.model_validate(item))
            except ValidationError as exc:
                error = exc
                where = [(".".join(map(str, e["loc"])), e["msg"]) for e in exc.errors()]
                index = item.get("index") if isinstance(item, dict) else None
                log.warning("enrich.batch.invalid_item", index=index, errors=where)
        if not kept:
            raise ValueError(f"none of the {len(value)} answers is valid, the last one: {error}")
        return kept
