import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { PlusCircle, Search } from "lucide-react";
import api from "../api/client";
import { AiEngineBadge, PriorityBadge, StatusBadge } from "../components/Badges";

export default function IncidentsListPage() {
  const [incidents, setIncidents] = useState([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("");
  const [loading, setLoading] = useState(true);

  const fetchIncidents = async () => {
    setLoading(true);
    try {
      const params = {};
      if (search.trim()) params.search = search.trim();
      if (statusFilter) params.status = statusFilter;
      if (priorityFilter) params.priority = priorityFilter;
      const res = await api.get("/incidents", { params });
      setIncidents(res.data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchIncidents();
  }, [statusFilter, priorityFilter]);

  const handleSearch = (e) => {
    e.preventDefault();
    fetchIncidents();
  };

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 20 }}>
        <div>
          <h1 style={{ fontSize: "1.55rem", fontWeight: 700 }}>All Incidents</h1>
          <p style={{ color: "#94a3b8", fontSize: "0.9rem" }}>
            Search, filter, inspect AI triage, runbooks, and verification status
          </p>
        </div>
        <Link to="/submit" className="btn btn-primary">
          <PlusCircle size={16} />
          Report Incident
        </Link>
      </div>

      <div className="card" style={{ marginBottom: 18 }}>
        <form onSubmit={handleSearch} style={{ display: "flex", flexWrap: "wrap", gap: 12 }}>
          <div style={{ position: "relative", flex: "1 1 240px" }}>
            <Search size={16} style={{ position: "absolute", left: 12, top: 13, color: "#64748b" }} />
            <input
              className="form-control"
              style={{ width: "100%", paddingLeft: 36 }}
              placeholder="Search ticket key, title, system..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>

          <select
            className="form-control"
            value={priorityFilter}
            onChange={(e) => setPriorityFilter(e.target.value)}
          >
            <option value="">All Priorities</option>
            <option value="P1">P1 Critical</option>
            <option value="P2">P2 High</option>
            <option value="P3">P3 Medium</option>
            <option value="P4">P4 Low</option>
          </select>

          <select
            className="form-control"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">All Statuses</option>
            <option value="triaged">Triaged</option>
            <option value="awaiting_approval">Awaiting Approval</option>
            <option value="verifying">Verifying</option>
            <option value="resolved">Resolved</option>
            <option value="escalated">Escalated</option>
            <option value="duplicate">Duplicate</option>
          </select>

          <button type="submit" className="btn btn-ghost">
            Filter
          </button>
        </form>
      </div>

      <div className="card">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Ticket</th>
                <th>Title & System</th>
                <th>Category</th>
                <th>Priority</th>
                <th>Status</th>
                <th>AI Engine</th>
                <th>Verification</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr>
                  <td colSpan={7} style={{ textAlign: "center", color: "#94a3b8" }}>
                    Loading incidents...
                  </td>
                </tr>
              ) : incidents.length === 0 ? (
                <tr>
                  <td colSpan={7} style={{ textAlign: "center", color: "#64748b" }}>
                    No matching incidents found.
                  </td>
                </tr>
              ) : (
                incidents.map((inc) => (
                  <tr key={inc.id}>
                    <td>
                      <Link to={`/incidents/${inc.id}`} style={{ color: "#38bdf8", fontWeight: 700 }}>
                        {inc.ticket_key}
                      </Link>
                    </td>
                    <td>
                      <Link to={`/incidents/${inc.id}`} style={{ fontWeight: 500 }}>
                        {inc.title}
                      </Link>
                      <div style={{ fontSize: "0.76rem", color: "#64748b" }}>
                        {inc.affected_system} · {inc.environment}
                        {inc.duplicate_of_key ? ` · Duplicate of ${inc.duplicate_of_key}` : ""}
                      </div>
                    </td>
                    <td style={{ fontSize: "0.84rem" }}>{inc.category}</td>
                    <td>
                      <PriorityBadge priority={inc.priority} />
                    </td>
                    <td>
                      <StatusBadge status={inc.status} />
                    </td>
                    <td>
                      <AiEngineBadge aiStatus={inc.ai_status} triageEngine={inc.triage_engine} />
                    </td>
                    <td style={{ fontSize: "0.82rem", textTransform: "capitalize" }}>
                      {inc.verification_status}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
