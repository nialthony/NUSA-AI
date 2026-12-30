# TOMBOL RT09

> **TOMBOL RT09 — AI Community Operating System** is a mobile-first web application for Indonesian RT/RW communities. It brings together resident reports, neighbourhood finances, announcements, activities, and AI-assisted community insights in one role-based workspace.

TOMBOL RT09 supports three user roles: **residents** report local issues and follow their status; **community administrators** triage reports, manage finances, publish community updates, and review analytics; and **super administrators** monitor platform-level activity. The product interface uses Bahasa Indonesia microcopy and is designed to work well on mobile devices.

## Contents

- [Key capabilities](#key-capabilities)
- [Architecture](#architecture)
- [Technology stack](#technology-stack)
- [Repository layout](#repository-layout)
- [Prerequisites](#prerequisites)
- [Local development](#local-development)
- [Deploy frontend ke GitHub Pages](#deploy-frontend-ke-github-pages)
- [Environment configuration](#environment-configuration)
- [Quality checks](#quality-checks)
- [Security and operational notes](#security-and-operational-notes)
- [Roadmap](#roadmap)
- [Reference documentation](#reference-documentation)

## Key capabilities

| Area | What TOMBOL RT09 provides |
|---|---|
| **Resident portal** | Dashboard, issue submission with image upload, report-status history, finance visibility, announcements, activities, and profile management. |
| **Smart reporting** | Residents can attach a photo to a report. The application can use AI to suggest the category, severity, issue summary, and recommended action. |
| **Admin command centre** | Community administrators can manage reports, update their status, work with resident and household data, record transactions, upload receipt evidence, and publish announcements. |
| **Community insights** | Analytics for report categories, severity, monthly trends, per-RT performance, report hotspots, and the Community Pulse score. |
| **Financial transparency** | Income and expense records, balance calculations, charts, and receipt evidence visible according to each role’s permissions. |
| **Ask TOMBOL RT09** | A conversational interface for questions about community information and operational data. |
| **Monthly report** | An AI-assisted community summary with a print-friendly view. |
| **Role-based access** | Separate resident, admin, and super-admin routes backed by JWT authentication. |

## Architecture

```mermaid
flowchart LR
    R[React + Tailwind frontend] -->|HTTPS / REST| API[FastAPI API\n/api]
    API --> DB[(PostgreSQL)]
    API --> S[Object storage\nreport photos and receipts]
    API --> AI[Optional AI provider\nimage analysis and summaries]
    R -->|role-aware routes| RES[Resident workspace]
    R -->|role-aware routes| ADM[Admin workspace]
    R -->|role-aware routes| SA[Super-admin workspace]
```

The browser application uses React Router for lazy-loaded public and protected routes. The API is mounted under `/api`. Database schema is managed by Alembic migrations (`alembic upgrade head` before starting; the Docker entrypoint does this automatically) and demonstration data is only seeded when `SEED_DEMO_DATA=true` is explicitly enabled. CORS, authentication cookies, community identity, Google Login, AI, and storage are configured through environment variables.

## Technology stack

| Layer | Main technologies |
|---|---|
| Frontend | React 19, React Router, Tailwind CSS, CRACO, Axios, Recharts, Leaflet, Lucide icons, and Sonner toasts. Dependencies are pinned in `frontend/yarn.lock` (Yarn Classic, `--frozen-lockfile`). [1] [2] |
| Backend | FastAPI, SQLAlchemy async, `asyncpg`, Pydantic, and Uvicorn. [3] [4] |
| Data | PostgreSQL 15+ with tables for users, households, residents, reports, report analysis, finance transactions, announcements, activities, metrics, conversations, report events, and notifications. [5] |
| Authentication | HttpOnly JWT cookies with role checks for `resident`, `admin`, and `superadmin`, plus optional Google Identity Services login. [6] [8] |
| Storage and AI | Local volume or S3-compatible object storage; optional OpenAI-compatible AI provider for vision analysis and textual summaries, with a deterministic mock fallback. |
| Testing | Pytest unit/API tests for backend security and correctness guards plus an Alembic migration smoke test; CI (`.github/workflows/ci.yml`) runs those and a frozen-lockfile frontend production build. [7] |

## Repository layout

```text
NUSA-AI/  # nama repo saat ini; produknya TOMBOL RT09
├── backend/
│   ├── server.py            # FastAPI application and API routes
│   ├── auth.py              # JWT creation, authentication, and role checks
│   ├── db.py                # Async SQLAlchemy / PostgreSQL setup
│   ├── models.py            # Database models
│   ├── ai_service.py        # AI provider integration and mock fallback
│   ├── analytics.py         # Community Pulse and reporting analytics
│   ├── storage.py           # Object-storage integration
│   ├── seed.py              # Demonstration data seeding
│   ├── alembic/             # Database migrations (alembic.ini alongside)
│   ├── Dockerfile           # Backend image (migrates on start)
│   ├── requirements.txt     # Pinned runtime dependencies
│   ├── requirements-dev.txt # Test/dev tools
│   └── tests/               # Backend test suites
├── frontend/
│   ├── src/pages/           # Public, resident, admin, and super-admin pages
│   ├── src/components/      # Layouts, maps, timeline, Ask TOMBOL RT09, shared UI
│   ├── src/context/         # Authentication and theme state
│   ├── src/lib/api.js       # Axios API client
│   ├── package.json         # Frontend scripts and dependencies
│   ├── yarn.lock            # Pinned frontend dependency tree
│   ├── Dockerfile           # Frontend build + nginx image
│   └── tailwind.config.js   # Tailwind configuration
├── docker-compose.yml       # db + backend + frontend stack
├── .github/workflows/ci.yml # Backend tests/migrations + frontend build
└── design_guidelines.json   # Product design guidance
```

## Prerequisites

Install the following before running TOMBOL RT09.

| Requirement | Suggested version | Purpose |
|---|---:|---|
| Node.js | 20 or later | Builds and runs the React frontend. |
| Yarn Classic | 1.22.x | Matches the package manager recorded in `frontend/package.json`. |
| Python | 3.11 or later | Runs the FastAPI backend. |
| PostgreSQL | 15 or later | Stores application data. |
| Git | Current stable release | Clones and manages the project source. |

## Local development

### 1. Clone the repository

```bash
git clone https://github.com/nialthony/NUSA-AI.git
cd NUSA-AI
```

### 2. Create a PostgreSQL database

Create a local development database and an application user using your normal PostgreSQL administration workflow. The backend expects an async SQLAlchemy connection string in `DATABASE_URL`.

```sql
CREATE USER nusa WITH PASSWORD 'replace-with-a-local-development-password';
CREATE DATABASE nusa_ai OWNER nusa;
```

### 3. Configure and run the backend

Create `backend/.env` using the template in [Environment configuration](#environment-configuration), then install dependencies and launch the API.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate              # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
alembic -c alembic.ini upgrade head     # create/upgrade schema (app no longer auto-creates tables)
uvicorn server:app --reload --host 0.0.0.0 --port 8000
```

The API is available at `http://localhost:8000`, with application endpoints under `http://localhost:8000/api`.

### 4. Configure and run the frontend

In a separate terminal, create `frontend/.env` and point it to the backend.

```dotenv
REACT_APP_BACKEND_URL=http://localhost:8000
```

Then install dependencies and start the React development server.

```bash
cd frontend
yarn install --frozen-lockfile
yarn start
```

Open `http://localhost:3000` in a browser. The frontend uses `REACT_APP_BACKEND_URL` to construct its `/api` base URL. If you use Google Login locally, set `GOOGLE_CLIENT_ID` in `backend/.env` and add `http://localhost:3000` to the authorized JavaScript origins in Google Cloud Console.

## Deploy with Docker Compose

Platform-agnostic stack (PostgreSQL + backend + frontend/nginx):

```bash
cp .env.example .env   # isi POSTGRES_PASSWORD, JWT_SECRET, CORS_ORIGINS, dll
docker compose up -d --build
```

Frontend di `http://localhost:3000`, API di `http://localhost:8000/api`
(port dari `FRONTEND_PORT`/`BACKEND_PORT`). Backend menjalankan
`alembic upgrade head` saat start. Untuk database lama yang skemanya sudah
terbentuk sebelum Alembic dipakai, jalankan sekali sebelum deploy pertama:

```bash
cd backend && alembic -c alembic.ini stamp head
```

Env wajib production: `JWT_SECRET` kuat, `CORS_ORIGINS` origin frontend asli,
`AUTH_COOKIE_SECURE=true` di belakang HTTPS, `GOOGLE_ALLOWED_EMAILS` dan/atau
`GOOGLE_ALLOWED_DOMAIN` bila pendaftaran Google dibuka, `AI_PROVIDER=external`
+ `AI_API_KEY` bila AI eksternal dipakai, dan storage `s3` (atau volume
persisten untuk `local`). `REACT_APP_BACKEND_URL` adalah build-time arg
frontend: ubah nilainya berarti rebuild image frontend.

## Deploy frontend ke GitHub Pages

GitHub Pages hanya melayani file statis, backend FastAPI **tidak** ikut jalan di sana.
Workflow `.github/workflows/pages.yml` membuild frontend (Yarn frozen lockfile) dengan
`PUBLIC_URL=/<nama-repo>` lalu deploy lewat GitHub Actions, sehingga situs proyek tampil di
`https://<owner>.github.io/<nama-repo>/` dan refresh rute dalam (mis. `/login`) ditangani
`frontend/public/404.html`.

Langkah mengaktifkan:

1. Pastikan `.github/workflows/pages.yml` ada di `main`.
2. Repo **Settings → Pages → Build and deployment → Source: GitHub Actions**.
3. (Opsional, untuk data live) Deploy backend terpisah (Render/Railway/VPS/`docker-compose.yml`),
   set `CORS_ORIGINS=https://<owner>.github.io` di backend, lalu set repository variable
   `REACT_APP_BACKEND_URL` ke URL publik backend (Settings → Secrets and variables → Actions →
   Variables) dan jalankan ulang workflow. Cookie login lintas origin butuh HTTPS di kedua sisi.
4. Tanpa `REACT_APP_BACKEND_URL`, situs tetap tampil sebagai halaman statis dengan status
   "backend belum terhubung": angka contoh ditandai apa adanya dan login/data belum aktif.

Catatan plan: Pages dari repo **private** butuh GitHub Pro/Team/Enterprise; di GitHub Free
repo harus publik. Situs Pages sendiri selalu publik di internet walau repo-nya private.

## Deploy backend (Render free + Neon free)

Frontend tetap di GitHub Pages; backend FastAPI jalan sebagai web service
Docker di Render (`render.yaml` di root repo) dengan database Postgres Neon.
Migrasi Alembic jalan otomatis saat container start (`backend/entrypoint.sh`,
bind `0.0.0.0:$PORT`), health check Render memakai `/api/health`.

Langkahnya (semua secret diisi langsung di dashboard, jangan lewat chat):

1. **Neon** (https://neon.tech, tanpa kartu kredit): buat project, pilih region
   Singapore bila tersedia, lalu salin *connection string* Postgres-nya
   (bentuk `postgresql://...?sslmode=require`). Tempel apa adanya nanti;
   backend menormalisasikannya untuk asyncpg.
2. **Render** (https://render.com): daftar/masuk dengan GitHub, **New →
   Blueprint**, pilih repo ini. Render membaca `render.yaml`
   (service `tombol-rt09-api`, plan free, region Singapore).
3. Isi environment variable yang diminta Blueprint:
   `DATABASE_URL` = connection string Neon,
   `SEED_DEMO_DATA=true` dan `DEMO_PASSWORD` = password demo **baru**
   (minimal 12 karakter; jangan pakai password lama yang pernah ada di
   riwayat repo) supaya akun demo `resident@nusa.demo` / `admin@nusa.demo` /
   `superadmin@nusa.demo` terbentuk. `JWT_SECRET` dibuat otomatis Render,
   `CORS_ORIGINS` dan cookie lintas situs (`COOKIE_SAMESITE=none`,
   `COOKIE_SECURE=true`) sudah terisi dari Blueprint.
   `GOOGLE_*` dan `AI_*` opsional (AI default `mock`).
4. Tunggu deploy hijau, catat URL backend (mis.
   `https://tombol-rt09-api.onrender.com`), cek `GET /api/health` = `ok`.
5. Di GitHub repo: **Settings → Secrets and variables → Actions → Variables**,
   set `REACT_APP_BACKEND_URL` ke URL backend itu, lalu jalankan ulang
   workflow **Deploy GitHub Pages** (Actions → Run workflow).
6. Buka situs Pages dan login dengan akun demo di atas. Setelah login live
   terverifikasi, pertimbangkan mematikan `SEED_DEMO_DATA` di Render.

Batasan free tier yang perlu diketahui: web service Render free tidur
setelah 15 menit tanpa traffic (bangun pertama ~1 menit, 750 jam
instance/bulan per workspace) dan filesystem-nya ephemeral, jadi file
upload dengan `STORAGE_BACKEND=local` hilang saat redeploy/spin-down
(pakai S3-compatible untuk permanen). Neon free: 1 GB storage dan
100 CU-hours per project per bulan, tanpa expiry database dan tanpa kartu
kredit; compute tidur setelah 5 menit idle. Postgres free bawaan Render
sengaja tidak dipakai karena kedaluwarsa 30 hari.


## CI

`.github/workflows/ci.yml` menjalankan unit test backend, smoke migrasi
SQLite (upgrade → downgrade → upgrade), dan build frontend dengan
`yarn install --frozen-lockfile`. Catatan: file workflow ini harus
ditambahkan manual lewat GitHub web bila automation yang mendorong repo
tidak memiliki izin `workflows`.


## Environment configuration

Never commit `.env` files or live secrets. Use unique local values for development and managed secret storage in deployed environments.

### Backend: `backend/.env`

Copy `backend/.env.example` to `backend/.env`. The application refuses to start when required production values are missing or unsafe.

```dotenv
# Required
DATABASE_URL=postgresql+asyncpg://nusa:replace-with-a-local-development-password@localhost:5432/nusa_ai
JWT_SECRET=replace-with-a-long-random-development-secret

# Development CORS; restrict to real origins in deployed environments
CORS_ORIGINS=http://localhost:3000

# Community identity
COMMUNITY_NAME=RT09 RW 04
VILLAGE_NAME=Dalangan, Tulung, Klaten
DEFAULT_RT=09
DEFAULT_RW=04

# Cookie policy. Local HTTP: false/lax. Production HTTPS: true; use none only when frontend/API are on different sites.
AUTH_COOKIE_SECURE=false
AUTH_COOKIE_SAMESITE=lax

# Google Login. This is a public OAuth client ID, not a secret.
GOOGLE_CLIENT_ID=replace-with-google-web-client-id
# New Google sign-ups are closed by default. Allowlist emails and/or one domain:
# GOOGLE_ALLOWED_EMAILS=warga1@example.id,warga2@example.id
# GOOGLE_ALLOWED_DOMAIN=warga.example.id

# AI. mock is usable without a key; external calls an OpenAI-compatible API.
AI_PROVIDER=mock
# AI_PROVIDER=external
# AI_API_KEY=replace-with-provider-key
# AI_BASE_URL=https://api.openai.com/v1
# AI_MODEL=gpt-4o-mini

# Storage: s3 or local. Use s3 for durable self-hosted production storage.
STORAGE_BACKEND=s3
# S3_BUCKET=replace-with-bucket
# AWS_ACCESS_KEY_ID=replace-with-access-key
# AWS_SECRET_ACCESS_KEY=replace-with-secret
# AWS_REGION=ap-southeast-1
# S3_ENDPOINT_URL=https://your-s3-compatible-endpoint

# Development only; leave false in production.
SEED_DEMO_DATA=false
# DEMO_PASSWORD=minimum-12-character-demo-password
```

| Variable | Required | Description |
|---|---:|---|
| `DATABASE_URL` | Yes | PostgreSQL async connection string consumed by SQLAlchemy. |
| `JWT_SECRET` | Yes | Secret used to sign and verify access tokens. Generate a long random value for every environment. |
| `CORS_ORIGINS` | Yes | Comma-separated exact frontend origins; do not use `*` with credentials. |
| `GOOGLE_CLIENT_ID` | Conditional | Google OAuth Web Client ID. Required for Google Login; safe to expose as frontend configuration. |
| `AI_PROVIDER` | No | Use `mock` for deterministic responses or `external` to call an OpenAI-compatible AI API. |
| `AI_API_KEY` / `AI_BASE_URL` / `AI_MODEL` | Conditional | Required key for `AI_PROVIDER=external`; base URL/model select the OpenAI-compatible provider. Store the key only in secrets. |
| `STORAGE_BACKEND` | Yes | `s3` for durable object storage or `local` for a mounted volume. |
| `S3_BUCKET` and AWS variables | Conditional | Required when `STORAGE_BACKEND=s3`. Compatible with AWS S3 and S3-compatible providers. |
| `SEED_DEMO_DATA` | No | Defaults to `false`; set to `true` only in isolated development and provide `DEMO_PASSWORD`. |

### Frontend: `frontend/.env`

Copy `frontend/.env.example` to `frontend/.env`. The Google Client ID is public; do not place `JWT_SECRET`, database credentials, or AI/storage secrets here.

```dotenv
REACT_APP_BACKEND_URL=http://localhost:8000
# Optional; backend /api/config is used when this is blank.
REACT_APP_GOOGLE_CLIENT_ID=
```

## Google Login setup

Create a **Web application OAuth client** in [Google Cloud Console](https://console.cloud.google.com/apis/credentials). Add the exact frontend origin to **Authorized JavaScript origins**, for example `http://localhost:3000` for local work and `https://app.example.id` for production. Copy the generated Client ID into `backend/.env` as `GOOGLE_CLIENT_ID`; optionally repeat it as `REACT_APP_GOOGLE_CLIENT_ID` in `frontend/.env`. No Google client secret is needed for this browser ID-token flow. The backend verifies the ID token audience and verified email. Existing accounts can always sign in; new Google accounts are only provisioned when the email is in `GOOGLE_ALLOWED_EMAILS` or its domain matches `GOOGLE_ALLOWED_DOMAIN` (both empty = sign-up closed).

Allowlisted new Google accounts are provisioned as `resident`. Promote an account to `admin` or `superadmin` through a controlled database/admin workflow; never allow a role to be selected from the login form.

## Quality checks

Run the following checks before creating a pull request.

| Check | Command | Notes |
|---|---|---|
| Build frontend | `cd frontend && yarn install --frozen-lockfile && yarn build` | Produces the optimized React bundle in `frontend/build`. |
| Run frontend tests | `cd frontend && yarn test` | Starts the configured Create React App test runner. |
| Run backend tests | `cd backend && python -m pytest tests/test_security_guards.py tests/test_batch3.py -n 0 -q` | Isolated guards + API correctness (SQLite temp), no external DB. Integration suites additionally need a running seeded backend + `DEMO_PASSWORD`. |
| Migration smoke | `cd backend && DATABASE_URL=sqlite+aiosqlite:////tmp/nusa.db alembic -c alembic.ini upgrade head` | Verifies the schema builds from empty. |
| Inspect API manually | Visit `http://localhost:8000/docs` | FastAPI exposes interactive API documentation while the development server is running. [3] |

## API notes

- List endpoints (`/api/reports`, `/api/reports/all`, `/api/residents`, `/api/households`,
  `/api/finance`, `/api/announcements`, `/api/activities`, `/api/superadmin/overview`) accept
  validated `limit` (1-500) and `offset` query parameters, filter/search in SQL, keep their
  existing response shape, and return the full count in the `X-Total-Count` header.
- `POST /api/reports` is schema-validated (category/severity enums, coordinate ranges).
  A raw client-supplied `analysis` block is ignored; AI analysis is only stored when the
  request carries the server-signed `analysis_token` returned by `POST /api/reports/analyze`.
- Money is stored as `Numeric(18,2)`/`Decimal` and serialised as JSON numbers.
  Resident/household counts in stats and analytics are the real registered counts.
- Uploads are streamed with an 8 MB hard cap (413) and verified by magic bytes, not extension.
- Operational CRUD: admins manage residents, households, transactions, announcements, and
  activities (`POST`/`PATCH`/`DELETE`); only superadmins change user roles
  (`PATCH /api/superadmin/users/{id}/role`, never their own, never the last superadmin).

## Security and operational notes

- **Do not use default or demonstration credentials in a deployed environment.** Keep `SEED_DEMO_DATA=false`, set a strong `JWT_SECRET`, and provision real users through Google Login or an administrative onboarding workflow.
- **Protect uploaded files.** Report images and financial receipts can contain personal or sensitive community information. Apply appropriate access controls and retention policies to the storage layer.
- **Restrict CORS in production.** Replace development origins with the exact deployed frontend domain or domains.
- **Use least-privilege AI and storage credentials.** Keep `AI_API_KEY` and storage keys outside the repository.
- **Review AI output before acting on it.** Report categorisation, severity, summaries, and recommendations are decision-support features; community administrators remain responsible for final decisions.

## Roadmap

The current product backlog identifies the following near-term improvements:

1. Report assignment to community staff and SLA tracking.
2. A detailed report page with richer follow-up context.
3. Finance-ledger exports in CSV and Excel formats.
4. Resident registration and household self-service.
5. Notification delivery integrations, including WhatsApp after a provider is selected and credentials are configured.
6. Longer-term work including multi-community onboarding, server-side PDF export, offline-first PWA support, activity RSVP records, streamed AI responses, and notification pagination.

## Contributing

Use a focused branch for each change and keep user-facing copy in Bahasa Indonesia unless the design direction intentionally changes. Before opening a pull request, run the relevant build and test commands, describe any data or environment-variable changes, and include screenshots for UI updates where possible.

## Reference documentation

[1]: https://react.dev/ "React documentation"
[2]: https://tailwindcss.com/docs "Tailwind CSS documentation"
[3]: https://fastapi.tiangolo.com/ "FastAPI documentation"
[4]: https://docs.sqlalchemy.org/ "SQLAlchemy documentation"
[5]: https://www.postgresql.org/docs/ "PostgreSQL documentation"
[6]: https://jwt.io/introduction "JSON Web Token introduction"
[7]: https://docs.pytest.org/ "pytest documentation"
[8]: https://developers.google.com/identity/gsi/web/guides/overview "Google Identity Services overview"
