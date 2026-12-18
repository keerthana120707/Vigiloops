import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Copy,
  Play,
  RefreshCw,
  ShieldAlert,
  Wrench,
} from "lucide-react";
import api from "../api/client";
import { AiEngineBadge, PriorityBadge, StatusBadge } from "../components/Badges";

export default function IncidentDetailPage() {
  const { id } = useParams();
  const [incident, setIncident] = useState(null);
  const [runbooks, setRunbooks] = useState([]);
  const [selectedRunbookId, setSelectedRunbookId] = useState("");
  const [justification, setJustification] = useState("");
  const [operatorConfirmed, setOperatorConfirmed] = useState(false);
  const [verifyNotes, setVerifyNotes] = useState("");
  const [escalateTo, setEscalateTo] = useState("Tier-2 On-Call SRE");
  const [escalateReason, setEscalateReason] = useState("");
  const [feedback, setFeedback] = useState(null);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);

  const loadIncident = async () => {
    setLoading(true);
    try {
      const [incRes, rbRes] = await Promise.all([
        api.get(`/incidents/${id}`),
        api.get("/runbooks"),
      ]);
      setIncident(incRes.data);
      setRunbooks(rbRes.data);
      if (incRes.data.recommended_runbook_id) {
        setSelectedRunbookId(String(incRes.data.recommended_runbook_id));
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadIncident();
  }, [id]);

  const handleExecuteRunbook = async () => {
    setBusy(true);
    setFeedback(null);
    try {
      const res = await api.post(`/incidents/${id}/execute-runbook`, {
        runbook_id: selectedRunbookId ? Number(selectedRunbookId) : null,
        justification: justification || "Operator triggered remediation runbook.",
      });
      setFeedback({
        type: res.data.requires_approval ? "warning" : res.data.executed ? "info" : "error",
        text: res.data.message,
        logs: res.data.step_logs,
      });
      await loadIncident();
    } catch (err) {
      setFeedback({ type: "error", text: err.response?.data?.detail || "Runbook execution failed." });
    } finally {
      setBusy(false);
    }
  };

  const handleVerify = async () => {
    setBusy(true);
    setFeedback(null);
    try {
      const res = await api.post(`/incidents/${id}/verify`, {
        operator_confirmed: operatorConfirmed,
        notes: verifyNotes,
      });
      setFeedback({
        type: res.data.passed ? "success" : "error",
        text: res.data.message,
        checks: res.data.checks,
      });
      await loadIncident();
    } catch (err) {
      setFeedback({ type: "error", text: err.response?.data?.detail || "Verification call failed." });
    } finally {
      setBusy(false);
    }
  };

  const handleEscalate = async (e) => {
    e.preventDefault();
    if (!escalateReason.trim()) return;
    setBusy(true);
    setFeedback(null);
    try {
      await api.post(`/incidents/${id}/escalate`, {
        escalated_to: escalateTo,
        reason: escalateReason,
      });
      setFeedback({ type: "warning", text: `Incident escalated to ${escalateTo}.` });
      setEscalateReason("");
      await loadIncident();
    } catch (err) {
      setFeedback({ type: "error", text: err.response?.data?.detail || "Escalation failed." });
    } finally {
      setBusy(false);
    }
  };

  const handleRetriage = async () => {
    setBusy(true);
    setFeedback(null);
    try {
      await api.post(`/incidents/${id}/retriage`);
      setFeedback({ type: "info", text: "Incident re-triaged." });
      await loadIncident();
    } catch (err) {
      setFeedback({ type: "error", text: err.response?.data?.detail || "Re-triage failed." });
    } finally {
      setBusy(false);
    }
  };

  if (loading && !incident) {
    return <div className="card">Loading incident details...</div>;
  }

  if (!incident) {
    return <div className="alert alert-error">Incident not found.</div>;
  }

  return (
    <div>
      <div style={{ marginBottom: 14 }}>
        <Link to="/incidents" style={{ display: "inline-flex", alignItems: "center", gap: 6, color: "#38bdf8", fontSize: "0.86rem" }}>
          <ArrowLeft size={15} />
          Back to All Incidents
        </Link>
      </div>

      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 16, marginBottom: 20 }}>
        <div>
          <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap", marginBottom: 6 }}>
            <span style={{ fontWeight: 800, color: "#38bdf8", fontSize: "1.1rem" }}>{incident.ticket_key}</span>
            <PriorityBadge priority={incident.priority} />
            <StatusBadge status={incident.status} />
            <AiEngineBadge aiStatus={incident.ai_status} triageEngine={incident.triage_engine} />
          </div>
          <h1 style={{ fontSize: "1.45rem", fontWeight: 700 }}>{incident.title}</h1>
          <div style={{ color: "#94a3b8", fontSize: "0.86rem", marginTop: 4 }}>
            Category: <strong>{incident.category}</strong> · System: <strong>{incident.affected_system}</strong> · Env:{" "}
            <strong>{incident.environment}</strong> · Reported by {incident.reporter_name}
          </div>
        </div>

        <button className="btn btn-ghost" onClick={handleRetriage} disabled={busy}>
          <RefreshCw size={15} />
          Re-run AI Triage
        </button>
      </div>

      {feedback && (
        <div className={`alert alert-${feedback.type}`}>
          <div style={{ fontWeight: 600 }}>{feedback.text}</div>
          {feedback.logs?.length > 0 && (
            <ul style={{ marginTop: 8, paddingLeft: 18 }}>
              {feedback.logs.map((l, idx) => (
                <li key={idx}>{l}</li>
              ))}
            </ul>
          )}
          {feedback.checks?.length > 0 && (
            <ul style={{ marginTop: 8, paddingLeft: 18 }}>
              {feedback.checks.map((c, idx) => (
                <li key={idx}>
                  {c.passed ? "PASS" : "FAIL"} — <strong>{c.name}</strong>: {c.detail}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {incident.ai_error_detail && (
        <div className="alert alert-warning">
          <strong>AI Status ({incident.ai_status}):</strong> {incident.ai_error_detail}
        </div>
      )}

      {incident.duplicate_of_key && (
        <div className="alert alert-info" style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <Copy size={16} />
          <span>
            Duplicate detection matched{" "}
            <Link to={`/incidents/${incident.duplicate_of_id}`} style={{ textDecoration: "underline", fontWeight: 700 }}>
              {incident.duplicate_of_key}
            </Link>{" "}
            with {Math.round((incident.similarity_score || 0) * 100)}% similarity.
          </span>
        </div>
      )}

      <div className="two-col" style={{ marginBottom: 20 }}>
        <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
          <div className="card">
            <div className="card-header">
              <div className="card-title">Complaint & Technical Analysis</div>
            </div>
            <p style={{ marginBottom: 14, color: "#e2e8f0" }}>{incident.description}</p>
            {incident.error_logs && (
              <pre
                style={{
                  background: "#070b14",
                  border: "1px solid var(--border)",
                  padding: 12,
                  borderRadius: 9,
                  fontSize: "0.8rem",
                  color: "#fca5a5",
                  overflowX: "auto",
                  marginBottom: 14,
                }}
              >
                {incident.error_logs}
              </pre>
            )}
            <div style={{ padding: 14, borderRadius: 10, background: "rgba(56, 189, 248, 0.06)", border: "1px solid rgba(56,189,248,0.2)" }}>
              <div style={{ fontSize: "0.8rem", color: "#38bdf8", fontWeight: 700, marginBottom: 4 }}>
                Triage Summary & Reasoning (Confidence: {Math.round((incident.ai_confidence || 0) * 100)}%)
              </div>
              <div style={{ fontSize: "0.88rem", marginBottom: 4 }}>{incident.ai_summary}</div>
              <div style={{ fontSize: "0.83rem", color: "#94a3b8" }}>{incident.ai_reasoning}</div>
            </div>
          </div>

          <div className="card">
            <div className="card-header">
              <div className="card-title">Action & Audit History (SQLite)</div>
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              {incident.history.map((h) => (
                <div
                  key={h.id}
                  style={{
                    padding: "10px 12px",
                    borderRadius: 9,
                    background: "rgba(255,255,255,0.02)",
                    borderLeft: "3px solid #6366f1",
                  }}
                >
                  <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.78rem", color: "#94a3b8" }}>
                    <span>
                      <strong>{h.actor_name}</strong> · {h.action_type}
                    </span>
                    <span>{new Date(h.created_at).toLocaleString()}</span>
                  </div>
                  <div style={{ fontSize: "0.87rem", marginTop: 3 }}>{h.message}</div>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
          <div className="card">
            <div className="card-header">
              <div className="card-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <Wrench size={17} color="#38bdf8" />
                Runbook Remediation
              </div>
            </div>

            <div className="form-group">
              <label className="form-label">Select Runbook</label>
              <select
                className="form-control"
                value={selectedRunbookId}
                onChange={(e) => setSelectedRunbookId(e.target.value)}
                disabled={incident.status === "resolved"}
              >
                <option value="">-- Choose runbook --</option>
                {runbooks.map((rb) => (
                  <option key={rb.id} value={rb.id}>
                    {rb.code} — {rb.title} ({rb.risk_level.toUpperCase()})
                  </option>
                ))}
              </select>
            </div>

            <div className="form-group">
              <label className="form-label">Execution Justification</label>
              <input
                className="form-control"
                placeholder="Reason for executing runbook..."
                value={justification}
                onChange={(e) => setJustification(e.target.value)}
                disabled={incident.status === "resolved"}
              />
            </div>

            <button
              className="btn btn-primary"
              style={{ width: "100%" }}
              onClick={handleExecuteRunbook}
              disabled={busy || incident.status === "resolved" || !selectedRunbookId}
            >
              <Play size={15} />
              Execute / Request Approval
            </button>
          </div>

          <div className="card">
            <div className="card-header">
              <div className="card-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <CheckCircle2 size={17} color="#10b981" />
                Post-Remediation Verification
              </div>
            </div>
            <p style={{ fontSize: "0.82rem", color: "#94a3b8", marginBottom: 12 }}>
              Vigiloops never marks an incident resolved until automated post-remediation checks pass.
            </p>
            <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 12 }}>
              <input
                id="op-confirm"
                type="checkbox"
                checked={operatorConfirmed}
                onChange={(e) => setOperatorConfirmed(e.target.checked)}
                disabled={incident.status === "resolved"}
              />
              <label htmlFor="op-confirm" style={{ fontSize: "0.84rem" }}>
                Operator confirmed service recovery
              </label>
            </div>
            <div className="form-group">
              <input
                className="form-control"
                placeholder="Verification notes..."
                value={verifyNotes}
                onChange={(e) => setVerifyNotes(e.target.value)}
                disabled={incident.status === "resolved"}
              />
            </div>
            <button
              className="btn btn-success"
              style={{ width: "100%" }}
              onClick={handleVerify}
              disabled={busy || incident.status === "resolved"}
            >
              <CheckCircle2 size={15} />
              Run Verification & Resolve
            </button>
          </div>

          <div className="card">
            <div className="card-header">
              <div className="card-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <ShieldAlert size={17} color="#ef4444" />
                Escalate Incident
              </div>
            </div>
            {incident.escalated_to && (
              <div className="alert alert-error">
                <AlertTriangle size={14} /> Escalated to <strong>{incident.escalated_to}</strong>:{" "}
                {incident.escalation_reason}
              </div>
            )}
            <form onSubmit={handleEscalate}>
              <div className="form-group">
                <input
                  className="form-control"
                  value={escalateTo}
                  onChange={(e) => setEscalateTo(e.target.value)}
                  disabled={incident.status === "resolved"}
                  required
                />
              </div>
              <div className="form-group">
                <input
                  className="form-control"
                  placeholder="Escalation reason..."
                  value={escalateReason}
                  onChange={(e) => setEscalateReason(e.target.value)}
                  disabled={incident.status === "resolved"}
                  required
                />
              </div>
              <button
                type="submit"
                className="btn btn-danger"
                style={{ width: "100%" }}
                disabled={busy || incident.status === "resolved"}
              >
                Escalate to Tier-2
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
}
