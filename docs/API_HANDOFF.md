# Combined AI Features API — Handoff

One FastAPI service exposing three AI-powered feature APIs, so only one thing gets
deployed/hosted instead of three. Each module is namespaced under its own
`/api/v1/<module>` prefix and has its own API key — they don't share auth, rate limits,
or any data.

**This service is stateless.** It does not use a database and does not persist
anything. Every endpoint takes a request and returns the full result directly in the
response. If you need to store generated content (quiz questions, posters, email
templates), your own application/database is responsible for that — not this API.

Interactive docs are served at `/docs` (Swagger UI) and `/redoc` once deployed; the raw
spec is at `/openapi.json`. This document is the narrative companion to those — read
this first, then use `/docs` for exact field-level detail while integrating.

---

## 1. For the deployment/infra team

### Running it

- `Dockerfile` builds a single image (`python:3.12-slim`), runs `gunicorn` with
  `uvicorn` workers on `$PORT` (default 8000). No `mangum`/Lambda adapter — this is
  built to run as a long-lived container (ECS/Fargate), not Lambda.
- `docker-compose.yml` is for local development only (`docker compose up`).
- Health check: `GET /health` → `{"status": "ok", "gemini_configured": true, "modules": [...]}`.
  Point your ECS target group / ALB health check here. The Dockerfile also has a
  built-in `HEALTHCHECK`.

### Configuration (environment variables)

Copy `.env.example` for the full list with defaults. In staging/production, set these
as real ECS task-definition environment variables / secrets (SSM Parameter Store or
Secrets Manager) — do not ship a `.env` file inside the image.

The only **required** variable for the service to actually generate anything is:

- `GEMINI_API_KEY` — shared Google Gemini API key used by all three modules.

Everything else has a safe default. Notably:

- `QUIZ_API_KEYS` / `POSTER_API_KEYS` / `EMAIL_API_KEYS` — comma-separated caller API
  keys, one list per module. **Leaving one empty disables auth for that module** (fine
  for local dev, not for anything reachable from the internet). Each module can be
  rotated/revoked independently.
- `CORS_ORIGINS` — comma-separated allowed browser origins, or `*`.
- `RATE_LIMIT_ENABLED`, `RATE_LIMIT_DEFAULT`, and per-module
  `{QUIZ,POSTER,EMAIL}_RATE_LIMIT_GENERATE` — protects the (slow, paid) Gemini calls
  from being hammered.
- `ENABLE_DOCS` — set `false` to turn off `/docs`, `/redoc`, `/openapi.json` once
  integration is finished, if the deployment is otherwise public-facing.

### Scaling caveat — read before running more than one ECS task

Rate limiting (`slowapi`) is **in-process memory**. It resets on restart and is **not
shared across multiple ECS tasks/containers**. Fine for a single task (which is the
whole point of this consolidation — one cheap, always-on task instead of three). If you
later scale to multiple tasks, each task enforces its own independent limit — swap in a
Redis-backed limiter at that point (`slowapi`/`limits` support this natively) if you
need a true shared limit.

### Storage / persistence

None. No database, no volume, no S3 bucket needed to run this service. Uploaded files
(quiz policy documents, poster logo/reference images) are processed in memory per
request and discarded — nothing is written to disk. This also means the service is
safe to run as multiple identical, disposable containers with no shared state.

---

## 2. For the frontend team

Base URL is whatever the deployment team gives you (e.g.
`https://api.yourcompany.com`). Every request to a module needs that module's
`X-API-Key` header (unless the deployment team left that module's key list empty for
early dev).

Import `docs/postman_collection.json` + `docs/postman_environment.json` into Postman to
try every endpoint immediately — set `baseUrl`, `quiz_api_key`, `poster_api_key`,
`email_api_key` in the environment and everything is pre-wired.

### 2.1 Quiz question generation — `/api/v1/quiz`

Stateless: send policy documents, get back generated multiple-choice questions in one
call. Your application is responsible for the actual quiz-taking UI, scoring, and
storing results — this endpoint only generates questions.

- `GET /api/v1/quiz/question-types` — lists which question types are selectable today
  (`multiple_choice` only right now) vs. planned for later, so you can build the type
  selector without hardcoding it.
- `POST /api/v1/quiz/generate` (multipart/form-data)
  - `documents` — one or more files (PDF/DOCX/PPTX/TXT/MD), the policy document(s) to
    generate questions from.
  - `num_questions` (int, default 10) — total questions, pooled across all uploaded
    documents (not per-document).
  - `difficulty` (`easy|medium|hard|mixed`, default `mixed`).
  - `question_types` (default `["multiple_choice"]`) — only `multiple_choice` is
    accepted today; sending anything else returns `400`.
  - `focus_instruction` (optional free text) — author-only guidance, never shown to
    learners.
  - **Response**: `{"questions": [...], "documents_used": [...], "warnings": [...]}`.
    Each question has `id`, `type`, `prompt`, `options` (4x `{id, label}`),
    `correct_option_ids` (exactly one, for `multiple_choice`), `explanation`,
    `category`, `difficulty`, `source_document` (which uploaded file it came from).
  - The response includes the correct answer — this endpoint is for the
    **authoring/generation step**, not for serving questions to a learner mid-quiz. Your
    own system should hide `correct_option_ids` from learners until they've answered.

### 2.2 Poster/banner generation — `/api/v1/poster`

- `GET /api/v1/poster/models` — lists the two generation profiles
  (`nano_banana` fast, `nano_banana_pro` high-fidelity) and their underlying models.
- `POST /api/v1/poster/generate` (multipart/form-data)
  - `instructions` (required), `type` (`banner|poster`), `output_language`,
    `font_selection`, `profile` (default `nano_banana`), optional `logo` and `sample`
    image uploads (PNG/JPG/WebP, 2MB cap each by default).
  - **Response**: `image_base64` + `thumbnail_base64` (JPEG, base64), plus `meta`
    (final dimensions, byte sizes, which model/profile was used, elapsed time) and
    `warnings`. Render with `<img src="data:image/jpeg;base64,{image_base64}">`.
  - `422` means the model declined to generate an image (safety filters, vague
    prompt) — a caller-input problem, don't blindly retry; `500` is a real server/model
    error.

### 2.3 Email template generation — `/api/v1/email-template`

- `GET /api/v1/email-template/config` — reference data (scenarios, tones, languages,
  design styles/complexity) for building the request form's dropdowns.
- `POST /api/v1/email-template/generate` (JSON body)
  - `customer_name` (required), `scenario` (id from `/config`, or `custom` +
    `custom_scenario_text`), `tone`, `language`, `additional_details`, `design_style`,
    `design_complexity`, optional `logo_base64` (data URL) and `assets` (array of
    `{name, type, data}` data URLs, up to 20, 5MB each by default).
  - **Response**: `{"subject": "...", "body_html": "...", "warnings": [...]}` — ready
    to render/send. `logo_base64`/`assets` are already substituted into the HTML;
    `warnings` flags anything that couldn't be substituted (e.g. placeholder not found).

### Common error shape

- `422` validation errors: `{"detail": "Validation failed", "errors": [{"field": "...", "message": "..."}]}`.
- `401`: missing/invalid `X-API-Key` for that module.
- `429`: rate limited, `Retry-After` header included.
- `502`/`500`: the AI provider call failed or the server misconfigured (e.g. missing
  `GEMINI_API_KEY`) — check `detail` for specifics.

---

## 3. For the backend/database team

This service does not store anything — there is nothing here to migrate or query
directly. Your job is to design the schema(s) that persist whatever the frontend
receives back from these endpoints, e.g.:

- **Quiz**: store the generated `questions` array (with `correct_option_ids` kept
  server-side/hidden from learner-facing reads) against whatever quiz/course entity you
  already have, plus your own attempt/answer/score tables for the take-quiz flow (that
  flow is intentionally not part of this API — see `app/modules/quiz/legacy/README.md`
  in the code for the previous project's schema if useful as a reference starting
  point, though it's not wired into this deployment).
- **Poster/banner**: if you want generated posters persisted/reusable rather than
  regenerated each time, store the returned image bytes (decode the base64) in your own
  object storage (e.g. S3) plus a metadata row (`meta` from the response — dimensions,
  model used, timestamp) referencing it.
- **Email template**: store `subject` + `body_html` (already fully resolved, logo/assets
  substituted) against whatever campaign/simulation entity you have.

None of the above is prescriptive — these are simply the response shapes you'll be
receiving and need to plan storage for.
