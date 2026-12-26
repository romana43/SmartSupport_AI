"""Serializable custom state shared by independently routed LangGraph nodes."""
from operator import add
from typing import Annotated, Literal, TypedDict

Complaint = Literal["damaged", "wrong_item", "changed_mind", "defect", "unknown"]
Remedy = Literal["refund", "replacement", "repair", "unspecified", "cancel"]
class Intent(TypedDict):
    complaint_type: Complaint
    remedy: Remedy
    evidence: str
class Order(TypedDict):
    order_id: str
    customer: str
    email: str
    product: str
    amount_pkr: int
    delivered: str
    unused: bool
    warranty_days: int
class OrderValidation(TypedDict):
    status: str
    claimed_product: str
    ordered_product: str
    reason: str
class PolicyResult(TypedDict):
    version: str
    age_days: int | None
    options: list[str]
    refund_eligible: bool
    reason: str
class Resolution(TypedDict):
    action: str
    explanation: str
class Event(TypedDict):
    agent: str
    detail: str
class SupportState(TypedDict, total=False):
    thread_id: str
    complaint: str
    order_id: str
    complaint_date: str
    claimed_product: str
    validation: OrderValidation
    requested_engine: str
    active_engine: str
    model: str
    engine_warning: str
    llm_route_attempted: bool
    intent: Intent
    order_checked: bool
    order: Order | None
    policy: PolicyResult
    resolution: Resolution
    choice: str
    clarification_sent: bool
    approval: str
    rejection_reason: str
    receipt: str
    outcome: str
    final_email_sent: bool
    status: str
    route: str
    steps: int
    events: Annotated[list[Event], add]

def log(agent: str, detail: str) -> list[Event]:
    return [{"agent":agent, "detail":detail}]
