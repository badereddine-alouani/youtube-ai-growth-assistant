DROP TABLE IF EXISTS explanations CASCADE;
DROP TABLE IF EXISTS channel_baselines CASCADE;
DROP TABLE IF EXISTS daily_metrics CASCADE;
DROP TABLE IF EXISTS videos CASCADE;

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
    PRIMARY KEY (video_id, date)
);

CREATE TABLE channel_baselines (
    metric        TEXT NOT NULL,      -- e.g. 'avg_view_percentage', 'relative_retention'
    window_videos INTEGER NOT NULL,   -- rolling window used
    mean          NUMERIC,
    stddev        NUMERIC,
    computed_at   TIMESTAMPTZ,
    PRIMARY KEY (metric, window_videos)
);

CREATE TABLE explanations (
    video_id      TEXT REFERENCES videos(video_id),
    generated_at  TIMESTAMPTZ,
    verdict       TEXT,               -- 'overperformed' | 'underperformed' | 'baseline'
    factors       JSONB,              -- ordered list of {metric, z_score, direction, note}
    recommendation TEXT,
    PRIMARY KEY (video_id, generated_at)
);