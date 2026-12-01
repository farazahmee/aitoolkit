# Combined AI Features API

Single FastAPI deployment exposing three previously-separate AI feature APIs under
one host, so only one thing needs deploying/hosting/monitoring instead of three:

- `/api/v1/quiz` — generate multiple-choice quiz questions from uploaded policy documents.
- `/api/v1/poster` — generate poster/banner images (+ thumbnail) from a text prompt.
- `/api/v1/email-template` — generate phishing-simulation email templates.

Stateless: no database, no persistent storage. Every endpoint returns its full result
in the response; the calling application owns persistence.

See [`docs/API_HANDOFF.md`](docs/API_HANDOFF.md) for the full frontend/backend/deploy
handoff (env vars, endpoints, request/response shapes, error format). Import
[`docs/postman_collection.json`](docs/postman_collection.json) +
[`docs/postman_environment.json`](docs/postman_environment.json) into Postman to try it
immediately.

## Local development

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then fill in GEMINI_API_KEY
uvicorn app.main:app --reload
```

Docs at `http://localhost:8000/docs`.

## Docker

```bash
docker compose up --build
```

## Project layout

```
app/
  main.py              # app assembly: middleware, routers, /health
  core/                # shared config, auth, rate limiting, error handlers
  modules/
    quiz/              # active: generate-only endpoint
      legacy/          # inactive quiz-taking/scoring flow, kept for reference (see its README)
    poster/
    email_template/
docs/
  API_HANDOFF.md
  openapi.json
  postman_collection.json
  postman_environment.json
```
