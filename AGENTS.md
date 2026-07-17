# AGENTS.md

Context for any AI coding agent (Antigravity, Claude Code, etc.) working in this repo.

## What this project is

**AI YouTube Growth Assistant** — a portfolio/side project that pulls a YouTube channel's own data, explains why a video over/underperformed relative to *that channel's own history*, and recommends what to try next. Full spec lives in `SPEC.md` — read it before making any architectural change.

The core idea: compare each video against a rolling statistical baseline of the channel's own recent videos (mean/stddev, z-scores), then use an LLM only to phrase the already-computed result — never to do the comparison itself. See `SPEC.md` §7 for the full two-stage design (deterministic factors → LLM phrasing).

Data source is a friend's channel, not the owner's own — Analytics API access requires Analyst/Editor permission or OAuth consent from them.

## Non-goals (do not build these without being asked)

- No real-time/streaming pipeline (Kafka etc.) — daily batch only
- No competitor analysis
- No trained ML model in v1 — statistical baselining only
- No Airflow — a scheduled script (cron/GitHub Actions) is enough
- No multi-channel/multi-tenant support — single channel, single user

## Known API constraints — do not design around metrics that don't exist

- **CTR and impressions are not available via the YouTube Analytics API, for any channel.** Never propose, scaffold, or reference a `ctr` or `impressions` field. Use `averageViewPercentage`, `relativeRetentionPerformance`, `engagedViews`, `estimatedMinutesWatched` instead.
- Retention curve data (`audienceWatchRatio`) has a non-trivial query shape — don't assume a simple field access.
- Traffic source and Analytics data lags ~1–2 days; don't write code that assumes same-day accuracy.

## Boundaries — read before generating code

This project is being built by a human who is *learning* while building it, using agent assistance deliberately, not as autopilot. Respect these boundaries:

**Do NOT generate without being explicitly asked, even if it seems like the obvious next step:**
- Database schema design (`CREATE TABLE` statements) — the human designs this; you may generate migration files *from* a schema they provide, not invent one
- The baseline/z-score computation logic (`SPEC.md` §7.1–7.2) — this is the core technical concept of the project and the human is implementing it themselves to understand it
- The LLM grounding prompt itself (`SPEC.md` §7.3) — wording and constraints here are a judgment call the human is making deliberately; you may critique or stress-test a prompt they've written, not author one from scratch

**Fine to generate freely:**
- Project scaffolding, Docker/Compose config, dependency management
- API route boilerplate *once the schema and logic it depends on already exist*
- Ingestion script plumbing (API auth flow, pagination, retry logic)
- Frontend components once the data shape is decided
- Tests for code that already exists and is stable
- Reviewing/critiquing code the human wrote, on request

**When in doubt:** propose the change and ask, rather than implementing it — especially for anything touching the schema or the decision-engine logic.

## Tech stack

- Backend: FastAPI, Python
- DB: PostgreSQL (`psycopg[binary]`), raw SQL — no ORM by design, to keep the human close to the schema and queries
- Ingestion: `google-api-python-client` + `google-auth-oauthlib`
- LLM stage: Claude or OpenAI API, low temperature, structured-input-only (see grounding rule above)
- Frontend: React or Streamlit (undecided)
- Deployment: Docker Compose

## Conventions

- Tests live under `tests/`, mirroring `app/` and `ingestion/` structure — see `SPEC.md` conventions if present, or ask before introducing a new top-level test layout
- Don't add dependencies for phases that haven't started yet — see `SPEC.md` §10 for phase order
- Secrets go in `.env` (gitignored), never `.env.example` or committed code
