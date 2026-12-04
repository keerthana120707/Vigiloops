from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


# --- Auth Schemas ---

class LoginRequest(BaseModel):
    username_or_email: str = Field(..., min_length=2)
    password: str = Field(..., min_length=4)


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    username: str = Field(..., min_length=3, max_length=100)
    full_name: str = Field(..., min_length=2, max_length=150)
    department: str = Field(default="Engineering", max_length=100)
    password: str = Field(..., min_length=6, max_length=128)


class UserOut(BaseModel):
    id: int
    email: str
    username: str
    full_name: str
    role: str
    department: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# --- Runbook & Service Schemas ---

class RunbookOut(BaseModel):
    id: int
    code: str
    title: str
    category: str
    description: str
    risk_level: str
    requires_approval: bool
    target_service: Optional[str]
    estimated_duration_sec: int
    steps: List[str] = Field(default_factory=list)
    verification_rule: str

    model_config = {"from_attributes": True}


class ManagedServiceOut(BaseModel):
    id: int
    name: str
    display_name: str
    category: str
    status: str
    latency_ms: float
    error_rate: float
    cache_entries: int
    active_connections: int
    last_checked_at: datetime

    model_config = {"from_attributes": True}


# --- Incident & Workflow Schemas ---

class IncidentCreate(BaseModel):
    title: str = Field(..., min_length=4, max_length=255)
    description: str = Field(..., min_length=10)
    affected_system: str = Field(default="general", max_length=150)
    environment: str = Field(default="production", max_length=50)
    error_logs: Optional[str] = None
    auto_remediate_if_safe: bool = False


class ActionHistoryOut(BaseModel):
    id: int
    incident_id: int
    actor_id: Optional[int]
    actor_name: str
    action_type: str
    message: str
    details_json: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class ApprovalRequestOut(BaseModel):
    id: int
    incident_id: int
    runbook_id: int
    runbook_code: Optional[str] = None
    runbook_title: Optional[str] = None
    incident_ticket_key: Optional[str] = None
    incident_title: Optional[str] = None
    requested_by_id: int
    requested_by_name: Optional[str] = None
    status: str
    justification: str
    reviewed_by_id: Optional[int]
    reviewed_by_name: Optional[str] = None
    review_comment: Optional[str]
    reviewed_at: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}


class ApprovalDecisionRequest(BaseModel):
    decision: str = Field(..., pattern="^(approve|reject)$")
    comment: Optional[str] = ""
    execute_immediately: bool = True


class ExecuteRunbookRequest(BaseModel):
    runbook_id: Optional[int] = None
    justification: Optional[str] = "Operator requested remediation runbook execution."


class VerifyIncidentRequest(BaseModel):
    operator_confirmed: bool = False
    notes: Optional[str] = ""


class EscalateIncidentRequest(BaseModel):
    escalated_to: str = Field(default="Tier-2 On-Call SRE", min_length=2, max_length=150)
    reason: str = Field(..., min_length=4)


class DuplicateCandidateOut(BaseModel):
    incident_id: int
    ticket_key: str
    title: str
    status: str
    priority: str
    similarity_score: float


class IncidentOut(BaseModel):
    id: int
    ticket_key: str
    title: str
    description: str
    affected_system: str
    environment: str
    error_logs: Optional[str]
    reporter_id: int
    reporter_name: Optional[str] = None
    assigned_to: Optional[str]
    category: str
    priority: str
    status: str
    ai_status: str
    triage_engine: str
    ai_summary: Optional[str]
    ai_reasoning: Optional[str]
    ai_confidence: Optional[float]
    ai_error_detail: Optional[str]
    duplicate_of_id: Optional[int]
    duplicate_of_key: Optional[str] = None
    similarity_score: Optional[float]
    recommended_runbook_id: Optional[int]
    recommended_runbook: Optional[RunbookOut] = None
    verification_status: str
    verification_notes: Optional[str]
    escalated_to: Optional[str]
    escalation_reason: Optional[str]
    escalated_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    resolved_at: Optional[datetime]


class IncidentDetailOut(IncidentOut):
    history: List[ActionHistoryOut] = Field(default_factory=list)
    approvals: List[ApprovalRequestOut] = Field(default_factory=list)
    duplicate_candidates: List[DuplicateCandidateOut] = Field(default_factory=list)


class RunbookExecutionResult(BaseModel):
    executed: bool
    requires_approval: bool
    approval_request_id: Optional[int] = None
    runbook_code: str
    status_after: str
    step_logs: List[str] = Field(default_factory=list)
    message: str


class VerificationResult(BaseModel):
    passed: bool
    status_after: str
    checks: List[Dict[str, Any]] = Field(default_factory=list)
    message: str


# --- Analytics Schemas ---

class AnalyticsSummaryOut(BaseModel):
    total_incidents: int
    open_incidents: int
    in_progress_incidents: int
    awaiting_approval_incidents: int
    verifying_incidents: int
    resolved_incidents: int
    escalated_incidents: int
    duplicate_incidents: int
    resolution_rate_pct: float
    escalation_rate_pct: float
    avg_resolution_minutes: Optional[float]
    gemini_triaged_count: int
    fallback_triaged_count: int
    ai_configured: bool
    by_priority: Dict[str, int]
    by_category: Dict[str, int]
    by_status: Dict[str, int]
    recent_timeline: List[Dict[str, Any]]
