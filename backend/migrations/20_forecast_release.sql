-- Forecast trial/release bookkeeping.  A revision is switched only after its
-- full 24-point forecast has been committed in the same transaction as the
-- active pointer update.
CREATE TABLE IF NOT EXISTS forecast_releases (
    revision INTEGER PRIMARY KEY REFERENCES flow_fits(revision),
    state VARCHAR(16) NOT NULL DEFAULT 'trial'
        CHECK (state IN ('trial', 'active', 'archived', 'stale', 'failed')),
    selected_method VARCHAR(32) NOT NULL DEFAULT 'holt_winters',
    use_new_method INTEGER NOT NULL DEFAULT 0 CHECK (use_new_method IN (0, 1)),
    origin_count INTEGER NOT NULL DEFAULT 0 CHECK (origin_count >= 0),
    observation_count INTEGER NOT NULL DEFAULT 0 CHECK (observation_count >= 0),
    adjustment_lpm DOUBLE PRECISION NOT NULL DEFAULT 0 CHECK (adjustment_lpm >= 0),
    old_overestimate_count INTEGER CHECK (old_overestimate_count >= 0),
    new_overestimate_count INTEGER CHECK (new_overestimate_count >= 0),
    old_mae DOUBLE PRECISION CHECK (old_mae >= 0),
    new_mae DOUBLE PRECISION CHECK (new_mae >= 0),
    selection_reason VARCHAR(240),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    activated_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS active_forecast (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    active_revision INTEGER NOT NULL REFERENCES flow_fits(revision),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS forecast_releases_state_idx
    ON forecast_releases(state);

-- Existing complete fits predate the release table.  Preserve the newest as
-- the active version so source-data revisions do not invalidate old coverage.
INSERT INTO forecast_releases (revision, state, selected_method, activated_at)
SELECT f.revision,
       CASE WHEN f.revision = (
                SELECT max(f2.revision)
                FROM flow_fits f2
                WHERE (
                    SELECT count(*)
                    FROM flow_forecast p2
                    WHERE p2.revision = f2.revision
                ) = 24
            ) THEN 'active' ELSE 'archived' END,
       'holt_winters',
       CURRENT_TIMESTAMP
FROM flow_fits f
JOIN flow_forecast p ON p.revision = f.revision
GROUP BY f.revision
HAVING count(*) = 24
ON CONFLICT (revision) DO NOTHING;

INSERT INTO active_forecast (id, active_revision)
SELECT 1, revision
FROM forecast_releases
WHERE state = 'active'
ORDER BY revision DESC
LIMIT 1
ON CONFLICT (id) DO NOTHING;
