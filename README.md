# Vigiloops — AI-Powered IT Incident Management System

Vigiloops is a full-stack IT incident triage, automated safe remediation, mandatory verification, and analytics platform built with **React + Vite**, **FastAPI**, **SQLite + SQLAlchemy**, and **Google Gemini AI**.

## Features
- **JWT Authentication & RBAC**: Login and registration with `admin`, `operator`, and `reporter` roles.
- **Gemini AI Triage + Honest Fallback**: Uses `google-genai` when `GEMINI_API_KEY` is configured in `backend/.env`. When unavailable or failing, records the honest status (`unavailable` / `error`) and falls back transparently to deterministic rule-based classification.
- **Automatic Categorization & Priority (`P1`–`P4`)**: Classifies incidents across 7 IT domains and assigns `P1`–`P4` priorities.
- **Duplicate Detection**: Detects similar active/recent incidents using token + sequence similarity.
- **Safe vs. Sensitive Runbooks**: Predefined safe runbooks execute directly (`verifying` state), while sensitive runbooks require `admin`/`operator` approval before execution.
- **Mandatory Post-Remediation Verification**: Incidents are never marked `resolved` without passing verification checks; failures and P1 criticals escalate automatically.
- **Audit Trail & Reports**: Full `action_history` stored in SQLite, live analytics, and CSV/JSON exports.

## Quick Start

### 1. Backend (FastAPI + SQLite)
```powershell
cd backend
copy .env.example .env   # Optionally add your GEMINI_API_KEY
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (React + Vite)
```powershell
cd frontend
npm install
npm run dev
```

### 3. Run Tests (Pytest)
```powershell
cd backend
python -m pytest -v
```

## Demo Credentials
- **Admin:** `admin` / `Admin@123`
- **Operator:** `operator` / `Operator@123`
- **Reporter:** `reporter` / `Reporter@123`
