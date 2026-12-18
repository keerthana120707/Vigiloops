import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Check, Shield, X } from "lucide-react";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function ApprovalsPage() {
  const { user } = useAuth();
  const [approvals, setApprovals] = useState([]);
  const [runbooks, setRunbooks] = useState([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const canDecide = user?.role === "admin" || user?.role === "operator";

  const loadData = async () => {
    setLoading(true);
    try {
      const [apRes, rbRes] = await Promise.all([
        api.get("/runbooks/approvals"),
        api.get("/runbooks"),
      ]);
      setApprovals(apRes.data);
      setRunbooks(rbRes.data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const decide = async (approvalId, decision) => {
    setError("");
    try {
      await api.post(`/runbooks/approvals/${approvalId}/decide`, {
        decision,
        comment: `${decision === "approve" ? "Approved" : "Rejected"} via Vigiloops Console`,
        execute_immediately: true,
      });
      await loadData();
    } catch (err) {
      setError(err.response?.data?.detail || "Action failed.");
    }
  };

  return (
    <div>
      <div style={{ marginBottom: 20 }}>
        <h1 style={{ fontSize: "1.55rem", fontWeight: 700 }}>Approvals & Safe Runbook Catalog</h1>
        <p style={{ color: "#94a3b8", fontSize: "0.9rem" }}>
          Sensitive actions (IP quarantine, session revocation, DB failover) require Admin/Operator approval before execution.
        </p>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {!canDecide && (
        <div className="alert alert-info">
          You are signed in as <strong>{user?.role}</strong>. Only <strong>admin</strong> or{" "}
          <strong>operator</strong> accounts can approve or reject sensitive runbooks.
        </div>
      )}

      <div className="card" style={{ marginBottom: 22 }}>
        <div className="card-header">
          <div className="card-title">Sensitive Action Approval Queue</div>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Ticket</th>
                <th>Runbook</th>
                <th>Requested By</th>
                <th>Justification</th>
                <th>Status</th>
                <th>Decision</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr>
                  <td colSpan={6} style={{ textAlign: "center", color: "#94a3b8" }}>
                    Loading approvals...
                  </td>
                </tr>
              ) : approvals.length === 0 ? (
                <tr>
                  <td colSpan={6} style={{ textAlign: "center", color: "#64748b" }}>
                    No approval requests yet.
                  </td>
                </tr>
              ) : (
                approvals.map((ap) => (
                  <tr key={ap.id}>
                    <td>
                      <Link to={`/incidents/${ap.incident_id}`} style={{ color: "#38bdf8", fontWeight: 700 }}>
                        {ap.incident_ticket_key}
                      </Link>
                      <div style={{ fontSize: "0.76rem", color: "#64748b" }}>{ap.incident_title}</div>
                    </td>
                    <td>
                      <strong>{ap.runbook_code}</strong>
                      <div style={{ fontSize: "0.76rem", color: "#94a3b8" }}>{ap.runbook_title}</div>
                    </td>
                    <td>{ap.requested_by_name}</td>
                    <td style={{ maxWidth: 280, fontSize: "0.84rem" }}>{ap.justification}</td>
                    <td>
                      <span
                        className={`badge ${
                          ap.status === "executed" || ap.status === "approved"
                            ? "badge-resolved"
                            : ap.status === "rejected"
                            ? "badge-escalated"
                            : "badge-awaiting_approval"
                        }`}
                      >
                        {ap.status}
                      </span>
                    </td>
                    <td>
                      {ap.status === "pending" ? (
                        <div style={{ display: "flex", gap: 6 }}>
                          <button
                            className="btn btn-success"
                            style={{ padding: "6px 10px", fontSize: "0.78rem" }}
                            disabled={!canDecide}
                            onClick={() => decide(ap.id, "approve")}
                          >
                            <Check size={14} /> Approve & Run
                          </button>
                          <button
                            className="btn btn-danger"
                            style={{ padding: "6px 10px", fontSize: "0.78rem" }}
                            disabled={!canDecide}
                            onClick={() => decide(ap.id, "reject")}
                          >
                            <X size={14} /> Reject
                          </button>
                        </div>
                      ) : (
                        <span style={{ fontSize: "0.8rem", color: "#94a3b8" }}>
                          Reviewed by {ap.reviewed_by_name || "—"}
                        </span>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div className="card-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <Shield size={17} color="#38bdf8" />
            Predefined Remediation Runbook Catalog
          </div>
        </div>
        <div className="equal-two-col">
          {runbooks.map((rb) => (
            <div
              key={rb.id}
              style={{
                padding: 14,
                borderRadius: 10,
                background: "rgba(255,255,255,0.02)",
                border: "1px solid var(--border)",
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 6 }}>
                <strong style={{ color: "#38bdf8" }}>{rb.code}</strong>
                <span className={`badge ${rb.requires_approval ? "badge-escalated" : "badge-resolved"}`}>
                  {rb.requires_approval ? "Sensitive · Approval Required" : "Safe · Auto-Runnable"}
                </span>
              </div>
              <div style={{ fontWeight: 600, marginBottom: 4 }}>{rb.title}</div>
              <div style={{ fontSize: "0.82rem", color: "#94a3b8", marginBottom: 8 }}>{rb.description}</div>
              <ul style={{ paddingLeft: 18, fontSize: "0.8rem", color: "#cbd5e1" }}>
                {rb.steps.map((s, idx) => (
                  <li key={idx}>{s}</li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
