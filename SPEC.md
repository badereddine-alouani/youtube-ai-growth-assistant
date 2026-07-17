# AI YouTube Growth Assistant — Technical Specification

**Status:** Draft v1
**Owner:** Badr
**Type:** Portfolio / side project

---

## 1. Problem Statement

Creators can see *what* happened to a video (views, retention, engagement) via YouTube Studio, but not *why*, and not *what to do next*. This project builds a system that:

1. Pulls a creator's own channel data via the YouTube APIs
2. Computes derived performance signals beyond the raw dashboard numbers
3. Generates a **specific, testable explanation** for why a video over/under-performed relative to the channel's own baseline
4. Recommends a next action (topic, format, or posting time) grounded in that channel's actual history — not generic advice

The differentiator is **explanation grounded in the channel's own historical distribution**, not a generic LLM summary of metrics. That's the one hard technical problem this project needs to solve well; everything else is supporting infrastructure and should be built no bigger than necessary to serve it.

## 2. Non-Goals (explicitly out of scope for v1)

To keep this buildable by one person in a reasonable timeframe:

- No real-time/streaming pipeline (Kafka, etc.) — daily batch is sufficient; YouTube Analytics data isn't real-time anyway
- No competitor analysis (requires data you don't have access to for other channels)
- No custom ML model training in v1 — start with statistical baselining + rule-based explanation, add a trained predictor only if the baseline approach proves the concept
- No Airflow for v1 — a scheduled script (cron / GitHub Actions) is enough at this data volume; add orchestration only if the pipeline actually grows complex enough to need it
- No multi-channel / multi-tenant support — single channel (yours), single user

## 3. System Architecture

```
YouTube Data API + YouTube Analytics API
              │
              ▼
     Ingestion script (scheduled daily)
              │
              ▼
        PostgreSQL / SQLite
              │
              ▼
      Backend API (FastAPI)
      ├── /videos, /analytics/*   (raw + derived metrics)
      └── /explain, /recommend    (decision engine)
              │
              ▼
        Frontend dashboard
```

Small, boring, and defensible in an interview beats large and hand-wavy. Add complexity only where the data or the demo actually requires it.

## 4. Data Ingestion

### 4.1 APIs
- **YouTube Data API v3** — video metadata (title, publish date, duration, tags, thumbnail)
- **YouTube Analytics API** (`GET https://youtubeanalytics.googleapis.com/v2/reports`) — `views`, `estimatedMinutesWatched`, `averageViewDuration`, `averageViewPercentage`, `engagedViews`, `relativeRetentionPerformance`, `subscribersGained`, `likes`, `comments`, `shares`, per-video daily time series

### 4.2 Known constraints (design around these, don't ignore them)
- **CTR / impressions are not available via the Analytics API for any channel** — confirmed against YouTube's own metrics reference, there is no impressions or click-through-rate metric in the API's catalog. That data only exists inside YouTube Studio's UI. Don't design any part of the explanation engine around CTR — it's simply not pullable, yours or your friend's channel.
- Retention **curve** (second-by-second) is only available via the Analytics API's `audienceWatchRatio` dimension — usable, but has a query-shape learning curve. Budget time for this. `relativeRetentionPerformance` is a strong substitute: YouTube itself computes retention relative to similar-length videos across all of YouTube, which is a less biased signal than a self-computed baseline.
- Because you're using a friend's channel, all Analytics API access requires either being added as Analyst/Editor on their channel, or them completing OAuth consent for your app's `yt-analytics.readonly` scope — `channel==MINE` in the query only resolves to whichever account authorized the request.
- API quota: Data API v3 default quota is 10,000 units/day — trivial for a single channel at daily batch frequency, but check current limits before building (they change).

### 4.3 Ingested record shape
```json
{
  "video_id": "abc123",
  "title": "...",
  "published_at": "2026-06-01T10:00:00Z",
  "duration_sec": 612,
  "date": "2026-07-16",
  "views": 12000,
  "engaged_views": 9800,
  "watch_time_min": 5400,
  "avg_view_duration_sec": 270,
  "avg_view_percentage": 0.44,
  "relative_retention_performance": 0.62,
  "subscribers_gained": 42,
  "traffic_sources": {"search": 0.40, "suggested": 0.50, "external": 0.10}
}
```

## 5. Database Schema

```sql
CREATE TABLE videos (
    video_id      TEXT PRIMARY KEY,
    title         TEXT NOT NULL,
    published_at  TIMESTAMPTZ NOT NULL,
    duration_sec  INTEGER,
    tags          TEXT[]
);

CREATE TABLE daily_metrics (
    video_id             TEXT REFERENCES videos(video_id),
    date                 DATE NOT NULL,
    views                INTEGER,
    engaged_views        INTEGER,
    watch_time_min       INTEGER,
    avg_view_duration_s  INTEGER,
    avg_view_percentage  NUMERIC(5,4),
    relative_retention   NUMERIC(5,4),
    subscribers_gained   INTEGER,
    traffic_search       NUMERIC(4,3),
    traffic_suggested    NUMERIC(4,3),
    traffic_external     NUMERIC(4,3),
    PRIMARY KEY (video_id, date)
);

CREATE TABLE channel_baselines (
    metric        TEXT NOT NULL,      -- e.g. 'avg_view_percentage', 'relative_retention'
    window_days   INTEGER NOT NULL,   -- rolling window used
    mean          NUMERIC,
    stddev        NUMERIC,
    computed_at   TIMESTAMPTZ,
    PRIMARY KEY (metric, window_days)
);

CREATE TABLE explanations (
    video_id      TEXT REFERENCES videos(video_id),
    generated_at  TIMESTAMPTZ,
    verdict       TEXT,               -- 'overperformed' | 'underperformed' | 'baseline'
    factors       JSONB,              -- ordered list of {metric, z_score, direction, note}
    recommendation TEXT
);
```

The `channel_baselines` table is the key structural addition versus the original draft — without it, "explain why this video performed well" has nothing to compare against and degenerates into just restating the numbers.

## 6. Backend API

| Endpoint | Method | Purpose |
|---|---|---|
| `/videos` | GET | List videos with latest metrics |
| `/videos/{id}` | GET | Full metric history for one video |
| `/analytics/trends?metric=views&window=90d` | GET | Channel-level time series |
| `/explain/{video_id}` | GET | Returns the explanation object (see §7) |
| `/recommend` | GET | Returns 1–3 ranked content suggestions |

`/explain` and `/recommend` are the only endpoints doing real work; the rest are straightforward data access and shouldn't take much design time.

## 7. Decision Engine (the actual hard part)

### 7.1 Baselining
For each metric (`avg_view_percentage`, `relative_retention_performance`, watch time per view, traffic-source mix), maintain a rolling mean and stddev over the channel's trailing N videos (e.g. last 20, excluding outliers >3σ to avoid one viral video skewing the baseline).

### 7.2 Explanation (structured stage — deterministic)
For a given video, compute a z-score per metric against the channel baseline. Rank factors by |z-score|, drop anything below a significance threshold (e.g. |z| < 0.5), and produce a structured object:

```json
{
  "video_id": "abc123",
  "verdict": "overperformed",
  "factors": [
    {"metric": "avg_view_percentage", "z_score": 2.1, "direction": "above", "pct_diff": 0.62},
    {"metric": "relative_retention_performance", "z_score": 1.4, "direction": "above", "pct_diff": null}
  ]
}
```

This stage is pure arithmetic — same input always produces the same factors. It is the only stage that touches the numbers.

### 7.3 Explanation (language stage — LLM, constrained)
Pass the structured factors object from §7.2 — **not raw metrics, not the video's full history** — to an LLM call to produce the human-readable explanation and recommendation.

**Grounding rule:** the LLM's job is phrasing, not analysis. The prompt should:
- Include only the ranked `factors` list (already-computed z-scores and directions) plus minimal video metadata (title, topic/tag)
- Explicitly instruct the model to reference only the factors provided, and never invent a metric, number, or cause not present in the input
- Ask for two outputs: a short explanation (grounded in the factors) and a recommendation (grounded in what has historically worked for this channel, from §7.4)
- Use a low temperature — this is a phrasing task, not a creative one

This keeps the actual reasoning (what's unusual, by how much) deterministic and auditable, while the LLM only handles turning `{"metric": "avg_view_percentage", "z_score": 2.1}` into "Average % viewed came in well above your channel norm." If the LLM call fails or times out, fall back to the templated note format as a non-LLM path — worth building this fallback regardless, since it also makes a good side-by-side comparison for a demo ("template output" vs. "LLM output" from the same structured factors).

### 7.4 Recommendation input (rule-based, feeds the LLM stage)
Rank the channel's own past topics/tags by a composite score (e.g. mean `avg_view_percentage` × mean watch-time-per-view, both baseline-normalized). This ranked list — not the LLM — is what determines *which* topics get recommended; the LLM's role in §7.3 is only to phrase the recommendation, not to choose it.

## 8. Frontend

Minimum viable dashboard, four views:
1. **Overview** — channel totals + trend sparkline
2. **Video detail** — metrics + the explanation object from §7.2, rendered as readable factors
3. **Recommendations** — top 1–3 suggested topics with the evidence behind each
4. **Trends** — views/watch-time over time

No need for a chat UI unless §7.4 is built.

## 9. Tech Stack

- **Ingestion:** Python, `google-api-python-client`
- **Storage:** SQLite for dev, PostgreSQL for anything beyond a toy dataset
- **Backend:** FastAPI
- **Language stage:** Claude or OpenAI API call, low temperature, structured-factors-in / short-explanation-out — with the templated fallback from §7.3 for when the call fails
- **Frontend:** React or a simple server-rendered dashboard (Streamlit is a legitimate, fast option for a v1 given this is your own tool, not a product)
- **Scheduling:** cron or GitHub Actions scheduled workflow
- **Deployment:** Docker Compose (backend + DB); frontend can be static or containerized alongside

## 10. Phased Plan

| Phase | Deliverable |
|---|---|
| 1 | Ingestion script + schema + a populated DB with your friend's real channel history |
| 2 | Baseline computation + structured factors (§7.2) working on real data |
| 3 | LLM language stage (§7.3) turning factors into explanation + recommendation text, with templated fallback |
| 4 | `/recommend` topic ranking (§7.4) feeding the LLM stage |
| 5 | Dashboard (Overview + Video detail + Recommendations) |
| 6 (stretch) | Chat interface on top of the same structured factors |
| 7 (stretch) | Docker packaging + polished README with screenshots |

Phases 1–5 are the demonstrable core. Treat 6–7 as bonus, not requirements — a working, honest v1 through phase 5 is a stronger artifact than an ambitious but broken v1 through phase 7.

## 11. Evaluation / What "done" looks like

- Explanation output is directly checkable against your own intuition for 5–10 known videos (does it flag the ones you already know overperformed/underperformed?)
- **Grounding check:** spot-check LLM-generated explanations against the structured factors that produced them — the explanation should never mention a metric, number, or cause absent from the input factors
- Recommendation output changes meaningfully as more data accumulates (not static)
- README states plainly what the system does and doesn't do — the statistical comparison is deterministic; the LLM only phrases it, and that distinction should be explicit rather than implied
