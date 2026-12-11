# Eco-Pilot AI — Agentic AI-Based Sustainability Intelligence Framework for SMEs

Eco-Pilot AI is a full-stack Django + DRF + Bootstrap 5 + Chart.js sustainability intelligence platform tailored for Indian Small and Medium Enterprises (SMEs). It monitors **Electricity (kWh, ₹)**, **Water (Litres/kL, ₹)**, and **Waste (kg/metric tonnes)** across a structured six-stage workflow.

## Six-Stage System Workflow

1. **Stage 1 — Resource Data Collection:** Manual daily, weekly, and monthly forms for Electricity, Water, and Waste with edit and delete support.
2. **Stage 2 — Data Transmission:** Validated REST API endpoints (`/api/electricity/`, `/api/water/`, `/api/waste/`).
3. **Stage 3 — Data Storage:** Structured SQLite (PostgreSQL-ready) database for industries, readings, thresholds, alerts, AI insights, and user profiles.
4. **Stage 4 — AI-Powered Resource Analysis:** Evaluates current vs previous vs historical average, thresholds, and per-unit efficiency; integrates an optional LLM API with a deterministic rule-based fallback engine.
5. **Stage 5 — Automatic Alert Generation:** Automatically triggers Warning (`+10%`) and Critical (`+25%`) alerts with duplicate consolidation, acknowledgement, and resolution tracking.
6. **Stage 6 — Dashboard Visualization & Reporting:** Interactive Chart.js dashboards, dynamic date range filters, transparent Sustainability Score (`0–100`), and downloadable ReportLab PDF/CSV reports.

## Quick Setup (Windows / Linux / macOS)

```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux/macOS:
# source venv/bin/activate

pip install -r requirements.txt
copy .env.example .env   # optional, for PostgreSQL or LLM API key
python manage.py migrate
python manage.py seed_demo_data --reset
python manage.py runserver
```

Open `http://127.0.0.1:8000/` in your browser.

### One-Click Demo Login
- **Email:** `demo@ecopilot.in`
- **Password:** `EcoPilot@2026`
- Or click **"Launch Interactive Demo Workspace"** on `/login/`.

## Simulated Indian SME Demonstration Dataset
Pre-seeded with **45 days** of clearly labelled simulated demonstration data for:
1. **Bengaluru Precision Manufacturing Unit** (Bengaluru, Karnataka) — includes the +45% electricity (`1,450 vs 1,000 kWh`), +50% water (`12,000 vs 8,000 L`), and +53.3% waste (`230 vs 150 kg`) alert demonstration scenario.
2. **Tiruppur EcoTextiles & Dyeing** (Tiruppur, Tamil Nadu)
3. **Mysuru Heritage Foods Pvt. Ltd.** (Mysuru, Karnataka)
4. **Pune AutoComp Precision Works** (Pune, Maharashtra)
5. **Ahmedabad PackWell Industries** (Ahmedabad, Gujarat)

> All demonstration records are marked `is_simulated=True` and labelled as simulated data in the UI and PDF reports.

## Optional LLM API & PostgreSQL Configuration
Copy `.env.example` to `.env`:
- Set `LLM_API_KEY` (and `LLM_API_URL`, `LLM_MODEL`) to enable live OpenAI-compatible LLM analysis server-side. If omitted or unavailable, Eco-Pilot AI automatically uses its rule-based sustainability engine.
- Set `DB_ENGINE=postgresql` along with `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT` to migrate from SQLite to PostgreSQL.

## Running Automated Tests

```bash
python manage.py test
```
