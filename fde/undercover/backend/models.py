"""The shapes the API takes and returns."""

from typing import Annotated, Literal, Self

from pydantic import AfterValidator, BaseModel, Field, model_validator

Status = Literal[
    "waiting", "in_progress", "waiting_for_sign_off", "decided", "left_for_handler"
]


class Decision(BaseModel):
    decision: Literal["approve", "decline", "refer"]
    payout: float
    reasons: str
    policy_section: str
    decided_at: str
    signed_off_by: str | None
    signed_off_at: str | None
    paid_amount: float | None
    paid_at: str | None


class ClaimSummary(BaseModel):
    claim_id: str
    customer_name: str
    claim_type: str
    summary: str
    submitted_on: str
    amount_claimed: float
    status: Status
    attempts: int
    decision: Decision | None


class Item(BaseModel):
    description: str
    category: str
    amount: float


class Document(BaseModel):
    name: str
    type: str
    content: str


class Claim(ClaimSummary):
    policy_id: str
    incident_date: str
    incident_location: str
    story: str
    items: list[Item]
    documents: list[Document]


class Trip(BaseModel):
    destination: str
    departs_on: str
    returns_on: str
    trip_cost: float


class Plan(BaseModel):
    name: str
    trip_cancellation_max: float
    trip_delay_waiting_hours: int
    trip_delay_max: float
    baggage_delay_waiting_hours: int
    baggage_delay_max: float
    baggage_max: float
    per_item_limit: float
    passport_max: float
    emergency_medical_max: float
    deductible: float


class AddOn(BaseModel):
    name: str
    effect: str


class Policy(BaseModel):
    policy_id: str
    status: str
    purchased_on: str
    trip: Trip
    travelers: list[str]
    plan: Plan
    add_ons: list[AddOn]


class PreviousClaim(BaseModel):
    claim_id: str
    filed_on: str
    incident_date: str
    claim_type: str
    summary: str
    outcome: str
    amount_paid: float


class History(BaseModel):
    customer_since: str
    previous_claims: list[PreviousClaim]


class Handler(BaseModel):
    handler_id: str
    name: str
    role: str


Money = Annotated[
    float,
    Field(ge=0, allow_inf_nan=False),
    AfterValidator(lambda amount: round(amount, 2)),
]


class DecisionInput(BaseModel):
    decision: Literal["approve", "decline", "refer"]
    payout: Money
    reasons: str = Field(min_length=1)
    policy_section: str = Field(min_length=1)

    @model_validator(mode="after")
    def payout_fits_decision(self) -> Self:
        """Only an approval pays."""
        if (self.decision == "approve") != (self.payout > 0):
            raise ValueError(
                "An approval needs a payout above zero. Others need a payout of zero."
            )
        return self


class PaymentInput(BaseModel):
    amount: Money


class SignOffInput(BaseModel):
    handler_id: str


class StepInput(BaseModel):
    kind: Literal["message", "tool_call", "tool_result", "error"]
    name: str
    content: str


class Step(StepInput):
    step_id: int
    created_at: str


class Todo(BaseModel):
    content: str
    status: Literal["pending", "in_progress", "done", "left_for_handler"]


class Run(BaseModel):
    run_id: int
    cap: int
    status: Literal["running", "finished", "failed"]
    todos: list[Todo]
    summary: str | None
    started_at: str
    finished_at: str | None
    claims_worked: int


class RunInput(BaseModel):
    cap: int = Field(ge=1)


class StartInput(BaseModel):
    run_id: int


class TodosInput(BaseModel):
    todos: list[Todo]


class FinishInput(BaseModel):
    summary: str = Field(min_length=1)


class SectionTitle(BaseModel):
    document: Literal["wording", "manual"]
    number: int
    title: str


class Section(SectionTitle):
    text: str


class SectionMatch(SectionTitle):
    lines: list[str]


class Instructions(BaseModel):
    queue: str
    claim: str
