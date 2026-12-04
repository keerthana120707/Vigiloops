import React from "react";

export function PriorityBadge({ priority }) {
  const cls = `badge badge-${(priority || "p3").toLowerCase()}`;
  return <span className={cls}>{priority}</span>;
}

export function StatusBadge({ status }) {
  const labels = {
    open: "Open",
    triaged: "Triaged",
    in_progress: "In Progress",
    awaiting_approval: "Awaiting Approval",
    verifying: "Verifying",
    resolved: "Resolved",
    escalated: "Escalated",
    duplicate: "Duplicate",
  };
  return <span className={`badge badge-${status}`}>{labels[status] || status}</span>;
}

export function AiEngineBadge({ aiStatus, triageEngine }) {
  if (aiStatus === "gemini_success" && triageEngine === "gemini") {
    return (
      <span className="badge badge-verifying" title="Classified by Google Gemini AI">
        Gemini AI
      </span>
    );
  }
  if (aiStatus === "error") {
    return (
      <span className="badge badge-escalated" title="Gemini API call failed; fell back to deterministic rules">
        Rule Fallback (AI Error)
      </span>
    );
  }
  return (
    <span className="badge badge-duplicate" title="GEMINI_API_KEY not configured; used deterministic rule classifier">
      Rule Fallback (No API Key)
    </span>
  );
}
