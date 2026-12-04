import json
import re
from dataclasses import dataclass
from typing import Optional

from ..config import settings

CATEGORIES = [
    "Network & Connectivity",
    "Authentication & Access",
    "Database & Storage",
    "Application & API",
    "Infrastructure & Compute",
    "Security & Compliance",
    "Hardware & Endpoint",
]

PRIORITIES = ["P1", "P2", "P3", "P4"]


@dataclass
class TriageResult:
    category: str
    priority: str
    summary: str
    reasoning: str
    confidence: float
    recommended_runbook_code: str
    ai_status: str  # gemini_success | unavailable | error
    triage_engine: str  # gemini | rule_based_fallback
    ai_error_detail: Optional[str] = None


CATEGORY_KEYWORDS = {
    "Security & Compliance": [
        "breach", "unauthorized", "phishing", "malware", "ransomware", "brute force",
        "suspicious ip", "intrusion", "attack", "ddos", "leak", "vulnerability", "cve",
    ],
    "Authentication & Access": [
        "login", "sso", "oauth", "jwt", "token", "password", "mfa", "2fa", "locked out",
        "401", "403", "forbidden", "okta", "ldap", "active directory", "session expired",
    ],
    "Database & Storage": [
        "database", "postgres", "mysql", "sqlite", "sql", "deadlock", "connection pool",
        "replication", "query", "timeout", "storage", "backup", "iops", "table lock",
    ],
    "Network & Connectivity": [
        "dns", "vpn", "firewall", "packet loss", "latency", "wifi", "ethernet", "gateway",
        "routing", "ssl", "tls", "certificate", "unreachable", "bgp", "socket",
    ],
    "Infrastructure & Compute": [
        "disk full", "cpu", "memory", "oom", "out of memory", "kubernetes", "docker",
        "pod", "node", "vm", "ec2", "container", "log rotation", "disk space",
    ],
    "Hardware & Endpoint": [
        "laptop", "printer", "monitor", "keyboard", "dock", "usb", "workstation",
        "battery", "hardware", "macbook", "bios", "headset",
    ],
    "Application & API": [
        "500", "502", "503", "504", "api", "endpoint", "crash", "exception", "bug",
        "ui", "frontend", "backend", "microservice", "worker", "billing", "checkout",
    ],
}

CATEGORY_TO_RUNBOOK = {
    "Network & Connectivity": "RB-NET-01",
    "Authentication & Access": "RB-AUTH-01",
    "Database & Storage": "RB-DB-01",
    "Application & API": "RB-APP-01",
    "Infrastructure & Compute": "RB-INFRA-01",
    "Security & Compliance": "RB-SEC-01",
    "Hardware & Endpoint": "RB-HW-01",
}


def _rule_based_triage(
    title: str,
    description: str,
    affected_system: str,
    environment: str,
    error_logs: Optional[str],
    ai_status: str,
    error_detail: Optional[str],
) -> TriageResult:
    text = f"{title} {description} {affected_system} {error_logs or ''}".lower()

    best_category = "Application & API"
    best_hits = 0
    matched_terms = []

    for cat, words in CATEGORY_KEYWORDS.items():
        hits = [w for w in words if re.search(rf"\b{re.escape(w)}\b", text)]
        if len(hits) > best_hits:
            best_hits = len(hits)
            best_category = cat
            matched_terms = hits

    # Priority scoring
    p1_signals = ["outage", "down", "completely unavailable", "all users", "production down",
                  "breach", "ransomware", "data loss", "payment failed", "503", "critical"]
    p2_signals = ["degraded", "slow", "intermittent", "timeout", "500", "502", "504",
                  "deadlock", "high cpu", "disk full", "cannot login", "401"]
    p4_signals = ["minor", "cosmetic", "typo", "question", "request", "how to", "feature"]

    env_lower = environment.lower()
    if any(sig in text for sig in p1_signals) and env_lower == "production":
        priority = "P1"
        prio_reason = "Detected critical production impact keywords."
    elif any(sig in text for sig in p1_signals) or (any(sig in text for sig in p2_signals) and env_lower == "production"):
        priority = "P2"
        prio_reason = "Detected significant service degradation or production error signals."
    elif any(sig in text for sig in p4_signals):
        priority = "P4"
        prio_reason = "Detected low-impact or informational indicators."
    else:
        priority = "P3"
        prio_reason = "Standard operational impact based on symptom severity and environment."

    runbook_code = CATEGORY_TO_RUNBOOK.get(best_category, "RB-APP-01")
    if best_category == "Database & Storage" and priority == "P1":
        runbook_code = "RB-DB-02"

    summary = f"[{priority} | {best_category}] {title.strip()}"
    terms_str = ", ".join(matched_terms) if matched_terms else "general operational symptoms"
    reasoning = (
        f"Rule-based fallback classifier matched {terms_str} in {environment} environment. "
        f"{prio_reason} Recommended runbook {runbook_code}."
    )
    confidence = round(min(0.88, 0.52 + best_hits * 0.09), 2)

    return TriageResult(
        category=best_category,
        priority=priority,
        summary=summary,
        reasoning=reasoning,
        confidence=confidence,
        recommended_runbook_code=runbook_code,
        ai_status=ai_status,
        triage_engine="rule_based_fallback",
        ai_error_detail=error_detail,
    )


def analyze_incident_with_gemini(
    title: str,
    description: str,
    affected_system: str,
    environment: str,
    error_logs: Optional[str] = None,
) -> TriageResult:
    """
    Analyze an IT incident using Google Gemini API if GEMINI_API_KEY is configured.
    Never fakes AI success: if the key is missing or the API fails, records the honest
    status/error and falls back transparently to deterministic rule-based triage.
    """
    api_key = (settings.gemini_api_key or "").strip()
    if not api_key:
        return _rule_based_triage(
            title,
            description,
            affected_system,
            environment,
            error_logs,
            ai_status="unavailable",
            error_detail="GEMINI_API_KEY is not configured in environment variables.",
        )

    prompt = f"""You are Vigiloops, a senior SRE IT Incident Triage AI.
Analyze the following IT incident report and return STRICT JSON matching this schema:
{{
  "category": one of {json.dumps(CATEGORIES)},
  "priority": one of ["P1", "P2", "P3", "P4"],
  "summary": "concise 1-sentence technical summary",
  "reasoning": "2-3 sentence explanation of root cause clues, priority justification, and impact",
  "confidence": float between 0.0 and 1.0,
  "recommended_runbook_code": one of ["RB-NET-01", "RB-AUTH-01", "RB-DB-01", "RB-DB-02", "RB-APP-01", "RB-INFRA-01", "RB-SEC-01", "RB-HW-01"]
}}

Priority definitions:
- P1: Complete production outage, security breach, or widespread user impact.
- P2: Severe degradation, partial outage, or critical component failing in production.
- P3: Moderate issue with workaround or non-production impact.
- P4: Minor issue, cosmetic bug, or informational request.

Incident Details:
- Title: {title}
- Environment: {environment}
- Affected System: {affected_system}
- Description: {description}
- Error Logs: {error_logs or "None provided"}
"""

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.1,
            ),
        )
        raw_text = (response.text or "").strip()
        if not raw_text:
            raise ValueError("Gemini API returned an empty response body.")

        parsed = json.loads(raw_text)
        category = parsed.get("category", "")
        if category not in CATEGORIES:
            category = "Application & API"

        priority = str(parsed.get("priority", "P3")).upper()
        if priority not in PRIORITIES:
            priority = "P3"

        valid_codes = {"RB-NET-01", "RB-AUTH-01", "RB-DB-01", "RB-DB-02", "RB-APP-01", "RB-INFRA-01", "RB-SEC-01", "RB-HW-01"}
        rb_code = parsed.get("recommended_runbook_code", "")
        if rb_code not in valid_codes:
            rb_code = CATEGORY_TO_RUNBOOK.get(category, "RB-APP-01")

        confidence = float(parsed.get("confidence", 0.85))
        confidence = max(0.0, min(1.0, round(confidence, 2)))

        return TriageResult(
            category=category,
            priority=priority,
            summary=str(parsed.get("summary") or title)[:400],
            reasoning=str(parsed.get("reasoning") or "Analyzed by Gemini AI."),
            confidence=confidence,
            recommended_runbook_code=rb_code,
            ai_status="gemini_success",
            triage_engine="gemini",
            ai_error_detail=None,
        )
    except Exception as exc:
        return _rule_based_triage(
            title,
            description,
            affected_system,
            environment,
            error_logs,
            ai_status="error",
            error_detail=f"Gemini API call failed ({type(exc).__name__}): {exc}",
        )
