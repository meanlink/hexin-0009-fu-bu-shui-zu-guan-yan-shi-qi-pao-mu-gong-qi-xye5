CREATE TABLE IF NOT EXISTS feed_control (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    revision INTEGER NOT NULL DEFAULT 0 CHECK (revision >= 0)
);
INSERT INTO feed_control(id) VALUES (1) ON CONFLICT (id) DO NOTHING;

CREATE TABLE IF NOT EXISTS air_circuits (
    code VARCHAR(20) PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    cabinet VARCHAR(60) NOT NULL,
    demand_lpm INTEGER NOT NULL CHECK (demand_lpm BETWEEN 10 AND 350),
    rest_hours INTEGER NOT NULL CHECK (rest_hours BETWEEN 0 AND 2)
);

CREATE TABLE IF NOT EXISTS pressure_log (
    hour TIMESTAMPTZ PRIMARY KEY,
    gauge_kpa DOUBLE PRECISION NOT NULL CHECK (gauge_kpa BETWEEN 80 AND 400),
    headroom_lpm DOUBLE PRECISION NOT NULL CHECK (headroom_lpm BETWEEN 0 AND 700)
);

CREATE TABLE IF NOT EXISTS flow_fits (
    revision INTEGER PRIMARY KEY CHECK (revision >= 48),
    observed_through TIMESTAMPTZ NOT NULL,
    count INTEGER NOT NULL CHECK (count >= 48),
    holdover_rmse DOUBLE PRECISION CHECK (holdover_rmse >= 0)
);
CREATE TABLE IF NOT EXISTS flow_forecast (
    revision INTEGER NOT NULL REFERENCES flow_fits(revision),
    hour TIMESTAMPTZ NOT NULL,
    headroom_lpm INTEGER NOT NULL CHECK (headroom_lpm BETWEEN 0 AND 700),
    PRIMARY KEY (revision, hour)
);

CREATE TABLE IF NOT EXISTS dispatches (
    code VARCHAR(20) PRIMARY KEY,
    circuit_code VARCHAR(20) NOT NULL REFERENCES air_circuits(code),
    title VARCHAR(100) NOT NULL,
    starts TIMESTAMPTZ NOT NULL,
    duration_hours INTEGER NOT NULL CHECK (duration_hours BETWEEN 1 AND 3),
    reserve_lpm INTEGER NOT NULL CHECK (reserve_lpm BETWEEN 0 AND 100),
    state VARCHAR(12) NOT NULL DEFAULT 'draft' CHECK (state IN ('draft', 'published', 'canceled')),
    published_by VARCHAR(120),
    published_at TIMESTAMPTZ,
    canceled_at TIMESTAMPTZ,
    CHECK (
        (state = 'draft' AND published_by IS NULL AND published_at IS NULL AND canceled_at IS NULL) OR
        (state = 'published' AND published_by IS NOT NULL AND published_at IS NOT NULL AND canceled_at IS NULL) OR
        (state = 'canceled' AND published_by IS NOT NULL AND published_at IS NOT NULL AND canceled_at IS NOT NULL)
    )
);
CREATE TABLE IF NOT EXISTS dispatched_hours (
    dispatch_code VARCHAR(20) NOT NULL REFERENCES dispatches(code),
    hour TIMESTAMPTZ NOT NULL,
    revision INTEGER NOT NULL,
    reserved_lpm INTEGER NOT NULL CHECK (reserved_lpm > 0),
    PRIMARY KEY (dispatch_code, hour),
    FOREIGN KEY (revision, hour) REFERENCES flow_forecast(revision, hour)
);
CREATE INDEX IF NOT EXISTS dispatched_hours_by_hour ON dispatched_hours(hour);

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
CREATE INDEX IF NOT EXISTS forecast_releases_state_idx ON forecast_releases(state);

CREATE TABLE IF NOT EXISTS active_forecast (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    active_revision INTEGER NOT NULL REFERENCES flow_fits(revision),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
