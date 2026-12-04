import re
from difflib import SequenceMatcher
from typing import List, Optional, Tuple
from sqlalchemy.orm import Session

from ..models import Incident

STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "in", "on", "at", "to", "for",
    "of", "and", "or", "with", "from", "by", "this", "that", "it", "be", "has", "have",
}


def _tokenize(text: str) -> set[str]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return {t for t in tokens if len(t) > 1 and t not in STOPWORDS}


def compute_similarity(
    title_a: str,
    desc_a: str,
    sys_a: str,
    title_b: str,
    desc_b: str,
    sys_b: str,
) -> float:
    text_a = f"{title_a} {desc_a}".strip().lower()
    text_b = f"{title_b} {desc_b}".strip().lower()

    tokens_a = _tokenize(text_a)
    tokens_b = _tokenize(text_b)

    if not tokens_a or not tokens_b:
        jaccard = 0.0
    else:
        jaccard = len(tokens_a & tokens_b) / len(tokens_a | tokens_b)

    seq_title = SequenceMatcher(None, title_a.lower(), title_b.lower()).ratio()
    seq_full = SequenceMatcher(None, text_a[:400], text_b[:400]).ratio()

    same_system_bonus = 0.12 if sys_a.lower() == sys_b.lower() and sys_a.lower() != "general" else 0.0
    score = (0.45 * jaccard) + (0.35 * seq_title) + (0.20 * seq_full) + same_system_bonus
    return round(min(1.0, score), 3)


def find_duplicate_candidates(
    db: Session,
    title: str,
    description: str,
    affected_system: str,
    exclude_incident_id: Optional[int] = None,
    candidate_threshold: float = 0.45,
    limit: int = 5,
) -> List[Tuple[Incident, float]]:
    query = db.query(Incident).filter(Incident.status != "duplicate")
    if exclude_incident_id is not None:
        query = query.filter(Incident.id != exclude_incident_id)

    recent_incidents = query.order_by(Incident.created_at.desc()).limit(100).all()

    scored: List[Tuple[Incident, float]] = []
    for inc in recent_incidents:
        score = compute_similarity(
            title,
            description,
            affected_system,
            inc.title,
            inc.description,
            inc.affected_system,
        )
        if score >= candidate_threshold:
            scored.append((inc, score))

    scored.sort(key=lambda pair: pair[1], reverse=True)
    return scored[:limit]
