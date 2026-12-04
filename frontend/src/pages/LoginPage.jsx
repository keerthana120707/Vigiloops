import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Lock, Mail, ShieldCheck, User, Building2 } from "lucide-react";
import { useAuth } from "../context/AuthContext";

export default function LoginPage() {
  const { login, register } = useAuth();
  const navigate = useNavigate();

  const [mode, setMode] = useState("login");
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [email, setEmail] = useState("");
  const [username, setUsername] = useState("");
  const [fullName, setFullName] = useState("");
  const [department, setDepartment] = useState("Engineering");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(identifier, password);
      } else {
        await register({
          email,
          username,
          full_name: fullName,
          department,
          password,
        });
      }
      navigate("/");
    } catch (err) {
      setError(err.response?.data?.detail || "Authentication failed. Please check your credentials.");
    } finally {
      setSubmitting(false);
    }
  };

  const fillDemo = (u, p) => {
    setMode("login");
    setIdentifier(u);
    setPassword(p);
    setError("");
  };

  return (
    <div
      style={{
        minHeight: "100vh",
        display: "grid",
        placeItems: "center",
        padding: 20,
        background:
          "radial-gradient(circle at 20% 20%, rgba(56,189,248,0.14), transparent 45%), radial-gradient(circle at 80% 80%, rgba(99,102,241,0.16), transparent 45%), #090e1a",
      }}
    >
      <div className="card" style={{ width: "100%", maxWidth: 440, padding: 28 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 20 }}>
          <div className="brand-icon" style={{ width: 42, height: 42, fontSize: "1.2rem" }}>
            V
          </div>
          <div>
            <h1 style={{ fontSize: "1.35rem", fontWeight: 700 }}>Vigiloops</h1>
            <p style={{ fontSize: "0.84rem", color: "#94a3b8" }}>
              AI-Powered IT Incident Management
            </p>
          </div>
        </div>

        <div style={{ display: "flex", gap: 8, marginBottom: 20 }}>
          <button
            type="button"
            className={`btn ${mode === "login" ? "btn-primary" : "btn-ghost"}`}
            style={{ flex: 1 }}
            onClick={() => {
              setMode("login");
              setError("");
            }}
          >
            Sign In
          </button>
          <button
            type="button"
            className={`btn ${mode === "register" ? "btn-primary" : "btn-ghost"}`}
            style={{ flex: 1 }}
            onClick={() => {
              setMode("register");
              setError("");
            }}
          >
            Create Account
          </button>
        </div>

        {error && <div className="alert alert-error">{error}</div>}

        <form onSubmit={handleSubmit}>
          {mode === "login" ? (
            <>
              <div className="form-group">
                <label className="form-label">Username or Email</label>
                <div style={{ position: "relative" }}>
                  <User size={16} style={{ position: "absolute", left: 12, top: 13, color: "#64748b" }} />
                  <input
                    className="form-control"
                    style={{ width: "100%", paddingLeft: 36 }}
                    placeholder="admin or admin@vigiloops.io"
                    value={identifier}
                    onChange={(e) => setIdentifier(e.target.value)}
                    required
                  />
                </div>
              </div>
              <div className="form-group">
                <label className="form-label">Password</label>
                <div style={{ position: "relative" }}>
                  <Lock size={16} style={{ position: "absolute", left: 12, top: 13, color: "#64748b" }} />
                  <input
                    type="password"
                    className="form-control"
                    style={{ width: "100%", paddingLeft: 36 }}
                    placeholder="Enter your password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                  />
                </div>
              </div>
            </>
          ) : (
            <>
              <div className="form-group">
                <label className="form-label">Full Name</label>
                <input
                  className="form-control"
                  placeholder="Sam Rivera"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  required
                />
              </div>
              <div className="form-group">
                <label className="form-label">Email</label>
                <div style={{ position: "relative" }}>
                  <Mail size={16} style={{ position: "absolute", left: 12, top: 13, color: "#64748b" }} />
                  <input
                    type="email"
                    className="form-control"
                    style={{ width: "100%", paddingLeft: 36 }}
                    placeholder="sam@company.com"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    required
                  />
                </div>
              </div>
              <div className="equal-two-col" style={{ gap: 12 }}>
                <div className="form-group">
                  <label className="form-label">Username</label>
                  <input
                    className="form-control"
                    placeholder="samr"
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    required
                  />
                </div>
                <div className="form-group">
                  <label className="form-label">Department</label>
                  <div style={{ position: "relative" }}>
                    <Building2 size={15} style={{ position: "absolute", left: 10, top: 13, color: "#64748b" }} />
                    <input
                      className="form-control"
                      style={{ width: "100%", paddingLeft: 32 }}
                      value={department}
                      onChange={(e) => setDepartment(e.target.value)}
                    />
                  </div>
                </div>
              </div>
              <div className="form-group">
                <label className="form-label">Password (min 6 chars)</label>
                <input
                  type="password"
                  className="form-control"
                  placeholder="Create password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  minLength={6}
                  required
                />
              </div>
            </>
          )}

          <button type="submit" className="btn btn-primary" style={{ width: "100%", marginTop: 6 }} disabled={submitting}>
            <ShieldCheck size={17} />
            {submitting ? "Authenticating..." : mode === "login" ? "Sign In to Vigiloops" : "Register & Sign In"}
          </button>
        </form>

        <div style={{ marginTop: 22, paddingTop: 16, borderTop: "1px solid var(--border)" }}>
          <div style={{ fontSize: "0.78rem", color: "#94a3b8", marginBottom: 8 }}>
            Quick Demo Accounts (click to autofill):
          </div>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
            <button type="button" className="btn btn-ghost" style={{ fontSize: "0.76rem", padding: "6px 10px" }} onClick={() => fillDemo("admin", "Admin@123")}>
              Admin (admin)
            </button>
            <button type="button" className="btn btn-ghost" style={{ fontSize: "0.76rem", padding: "6px 10px" }} onClick={() => fillDemo("operator", "Operator@123")}>
              SRE Operator (operator)
            </button>
            <button type="button" className="btn btn-ghost" style={{ fontSize: "0.76rem", padding: "6px 10px" }} onClick={() => fillDemo("reporter", "Reporter@123")}>
              Reporter (reporter)
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
