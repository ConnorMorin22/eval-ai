"""The framework content (spec section 6.2). Shared by the app and the exported kit."""

from typing import Annotated, Any, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator

Severity = Literal["critical", "major", "minor"]
Split = Literal["dev", "test"]
Verdict = Literal["pass", "fail"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Task(Strict):
    summary: str
    input_description: str
    output_description: str


class Risk(Strict):
    id: str
    rank: int = Field(ge=1)
    statement: str
    harm: str
    critical: bool


class Source(Strict):
    kind: Literal["turn", "judgment", "document"]
    id: str
    quote: str


class Criterion(Strict):
    id: str
    statement: str
    severity: Severity
    risk_ids: list[str]
    pass_example: str
    fail_example: str
    sources: list[Source]


class Case(Strict):
    id: str
    input: str
    tags: list[str] = []
    criterion_ids: list[str]
    reference: dict[str, Any] | None = None
    status: Literal["confirmed", "unconfirmed"] = "unconfirmed"
    origin: Literal["synthetic", "uploaded"] = "synthetic"
    split: Split


class NoConfig(Strict):
    pass


class FieldConfig(Strict):
    field: str


class NumberConfig(FieldConfig):
    tolerance: float = Field(ge=0)


class SetConfig(FieldConfig):
    allowed: list[Any]


class TextConfig(FieldConfig):
    pattern: str
    should_match: bool


class WordConfig(FieldConfig):
    min: int = Field(default=0, ge=0)
    max: int = Field(ge=0)


class JudgeConfig(Strict):
    question: str
    pass_definition: str
    fail_definition: str


class GraderBase(Strict):
    id: str
    criterion_id: str


class SchemaValid(GraderBase):
    type: Literal["schema_valid"]
    config: NoConfig = NoConfig()


class FieldEqualsReference(GraderBase):
    type: Literal["field_equals_reference"]
    config: FieldConfig


class NumberWithin(GraderBase):
    type: Literal["number_within"]
    config: NumberConfig


class FieldInSet(GraderBase):
    type: Literal["field_in_set"]
    config: SetConfig


class TextMatches(GraderBase):
    type: Literal["text_matches"]
    config: TextConfig


class WordCount(GraderBase):
    type: Literal["word_count"]
    config: WordConfig


class LlmJudge(GraderBase):
    type: Literal["llm_judge"]
    config: JudgeConfig


Grader = Annotated[
    Union[
        SchemaValid, FieldEqualsReference, NumberWithin, FieldInSet, TextMatches, WordCount, LlmJudge
    ],
    Field(discriminator="type"),
]


class Agent(Strict):
    prompt: str
    model: str
    effort: Literal["low", "medium", "high", "xhigh", "max"]
    basis_hash: str


class Scoring(Strict):
    major_threshold: float = Field(default=0.85, ge=0, le=1)
    critical_trials: int = Field(default=3, ge=1)
    default_trials: int = Field(default=1, ge=1)


class Gap(Strict):
    topic: str
    description: str


class OpenIssue(Strict):
    source: str
    description: str


class Framework(Strict):
    task: Task
    output_schema: dict[str, Any]
    risks: list[Risk]
    criteria: list[Criterion]
    cases: list[Case]
    graders: list[Grader]
    agent: Agent
    scoring: Scoring = Scoring()
    gaps: list[Gap] = []
    open_issues: list[OpenIssue] = []

    @field_validator("output_schema")
    @classmethod
    def restore_field_order(cls, schema: dict[str, Any]) -> dict[str, Any]:
        """Postgres jsonb loses key order, and the model writes fields in schema order."""
        fields = schema.get("properties", {})
        order = [f for f in schema.get("required", []) if f in fields]
        order += sorted(fields.keys() - set(order))
        head = {k: schema[k] for k in ("type",) if k in schema}
        rest = {k: schema[k] for k in ("required", "additionalProperties") if k in schema}
        other = {k: v for k, v in schema.items() if k not in {*head, *rest, "properties"}}
        # "type" first, then "enum" or "items"
        ordered = {f: dict(sorted(fields[f].items(), key=lambda i: (i[0] != "type", i[0]))) for f in order}
        return {**head, "properties": ordered, **rest, **other}


class Label(Strict):
    """One sample output with the expert's verdict."""

    id: str
    case_id: str
    display_order: int
    split: Literal["learn", "holdout"]
    output: dict[str, Any]
    verdict: Verdict
    reason: str | None = None
    planted_flaw: dict[str, str] | None = None


class JudgeSettings(Strict):
    model: str
    effort: Literal["low", "medium", "high", "xhigh", "max"]
