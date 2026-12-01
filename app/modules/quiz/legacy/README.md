# Legacy quiz-taking module (INACTIVE)

This folder holds the original quiz-taking / scoring flow from the standalone quiz
generator project (create quiz -> upload docs -> generate + persist -> start attempt ->
next question -> submit answer -> results).

**It is not imported by `app/main.py` and is not part of the deployed API.** The
current scope is generation-only (`/api/v1/quiz/generate`) - the calling application
already has its own quiz-taking/scoring UI and database, so persistence here would be
duplicate.

Kept for reference in case a future project wants this flow inside this service. To
reactivate it:

1. Add `sqlalchemy` (see `requirements-legacy.txt` in the repo root) to the main
   `requirements.txt`.
2. Point `DATABASE_URL` at a real database (Postgres recommended - do not use SQLite in
   a multi-task ECS deployment, its on-disk file won't be shared/durable across tasks).
3. Wire `router_quizzes.router` and `router_attempts.router` into `app/main.py` via
   `app.include_router(...)`, and call `Base.metadata.create_all(bind=engine)` (or better,
   set up real Alembic migrations) at startup.
4. Decide on file storage for uploaded documents (`storage.py` supports local disk or S3 -
   use S3 for ECS since container disk isn't durable/shared).
