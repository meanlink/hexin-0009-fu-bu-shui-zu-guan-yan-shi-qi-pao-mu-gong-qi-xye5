"""Atomic forecast version switching and hour-level version resolution."""
from datetime import timedelta

from fastapi import HTTPException

from airlock.models import HORIZON
from airlock.telemetry import control

BLOCKED_STATES = {"trial", "stale", "failed"}
USABLE_STATES = {"active", "archived"} | {None}


def get_active_revision(db, lock=False):
    suffix = " FOR UPDATE" if lock else ""
    row = db.one(f"SELECT active_revision FROM active_forecast WHERE id = 1{suffix}")
    return row["active_revision"] if row else None


def version_is_complete(db, revision):
    rows = db.all(
        "SELECT hour FROM flow_forecast WHERE revision = %s ORDER BY hour",
        (revision,),
    )
    if len(rows) != HORIZON:
        return False
    return all(
        right["hour"] - left["hour"] == timedelta(hours=1)
        for left, right in zip(rows, rows[1:])
    )


def release_state(db, revision):
    row = db.one(
        "SELECT state FROM forecast_releases WHERE revision = %s", (revision,)
    )
    return row["state"] if row else None


def mark_trials_stale(db, revision=None):
    """Source-data updates void unpublished trial calculations.

    With ``revision`` supplied, a trial for another revision is voided. Without
    it, every row still in the unpublished ``trial`` state is marked stale.
    """
    if revision is None:
        return db.execute(
            "UPDATE forecast_releases SET state = 'stale' WHERE state = 'trial'",
        )
    return db.execute(
        """
        UPDATE forecast_releases
           SET state = 'stale'
         WHERE state = 'trial' AND revision <> %s
        """,
        (revision,),
    )


invalidate_trials = mark_trials_stale
invalidate_stale_trials = mark_trials_stale
void_unpublished_trials = mark_trials_stale


def _metrics_values(evaluation):
    if not evaluation:
        return {
            "selected_method": "holt_winters",
            "use_new_method": 0,
            "origin_count": 0,
            "observation_count": 0,
            "adjustment_lpm": 0,
            "old_overestimate_count": None,
            "new_overestimate_count": None,
            "old_mae": None,
            "new_mae": None,
            "selection_reason": None,
        }
    old = evaluation.get("old", {})
    new = evaluation.get("new", {})
    return {
        "selected_method": evaluation.get("selected_method", "holt_winters"),
        "use_new_method": 1 if evaluation.get("use_new_method") else 0,
        "origin_count": evaluation.get("origin_count", 0),
        "observation_count": evaluation.get("observations", 0),
        "adjustment_lpm": evaluation.get("overprediction_adjustment_lpm", 0),
        "old_overestimate_count": old.get("overestimates"),
        "new_overestimate_count": new.get("overestimates"),
        "old_mae": old.get("mae"),
        "new_mae": new.get("mae"),
        "selection_reason": evaluation.get("reason"),
    }


def upsert_release(db, revision, evaluation=None, state="trial"):
    metrics = _metrics_values(evaluation)
    db.execute(
        """
        INSERT INTO forecast_releases(
            revision, state, selected_method, use_new_method, origin_count,
            observation_count, adjustment_lpm, old_overestimate_count,
            new_overestimate_count, old_mae, new_mae, selection_reason
        ) VALUES (
            %(revision)s, %(state)s, %(selected_method)s, %(use_new_method)s,
            %(origin_count)s, %(observation_count)s, %(adjustment_lpm)s,
            %(old_overestimate_count)s, %(new_overestimate_count)s,
            %(old_mae)s, %(new_mae)s, %(selection_reason)s
        )
        ON CONFLICT (revision) DO UPDATE SET
            state = EXCLUDED.state,
            selected_method = EXCLUDED.selected_method,
            use_new_method = EXCLUDED.use_new_method,
            origin_count = EXCLUDED.origin_count,
            observation_count = EXCLUDED.observation_count,
            adjustment_lpm = EXCLUDED.adjustment_lpm,
            old_overestimate_count = EXCLUDED.old_overestimate_count,
            new_overestimate_count = EXCLUDED.new_overestimate_count,
            old_mae = EXCLUDED.old_mae,
            new_mae = EXCLUDED.new_mae,
            selection_reason = EXCLUDED.selection_reason
        """,
        {"revision": revision, "state": state, **metrics},
    )


def activate_revision(db, revision, evaluation=None):
    """Switch the sole active pointer after verifying all 24 hourly points."""
    # Lock the source/version ledger before changing the pointer.
    control(db, lock=True)
    if not version_is_complete(db, revision):
        upsert_release(db, revision, evaluation, state="failed")
        raise HTTPException(409, "新版 24 小时预测尚未齐备，继续使用旧版预测签发")

    db.execute(
        "UPDATE forecast_releases SET state = 'archived' WHERE state = 'active'"
    )
    upsert_release(db, revision, evaluation, state="active")
    db.execute(
        """
        UPDATE forecast_releases
           SET state = 'active', activated_at = CURRENT_TIMESTAMP
         WHERE revision = %s
        """,
        (revision,),
    )
    db.execute(
        """
        INSERT INTO active_forecast(id, active_revision, updated_at)
        VALUES (1, %s, CURRENT_TIMESTAMP)
        ON CONFLICT (id) DO UPDATE
           SET active_revision = EXCLUDED.active_revision,
               updated_at = CURRENT_TIMESTAMP
        """,
        (revision,),
    )
    return revision


def switch_forecast(db, revision):
    """Explicit switch entry point for an already-stored complete trial."""
    state = release_state(db, revision)
    if state in BLOCKED_STATES:
        raise HTTPException(409, "该试算已作废或未完成，不能切换")
    return activate_revision(db, revision)


# Domain-language aliases.
commit_forecast = switch_forecast
publish_forecast = switch_forecast
promote_forecast = switch_forecast


def preferred_revision(db, source_revision):
    """Revision shown on the board: current complete result, else active old."""
    fit = db.one("SELECT revision FROM flow_fits WHERE revision = %s",
                 (source_revision,))
    state = release_state(db, source_revision) if fit else None
    if fit and state not in BLOCKED_STATES:
        return source_revision

    active = get_active_revision(db)
    if active is not None:
        return active

    row = db.one(
        """
        SELECT p.revision
          FROM flow_forecast p
          LEFT JOIN forecast_releases r ON r.revision = p.revision
         WHERE r.state IS NULL OR r.state IN ('active', 'archived')
         GROUP BY p.revision, r.state
         ORDER BY CASE r.state WHEN 'active' THEN 0 ELSE 1 END,
                  p.revision DESC
         LIMIT 1
        """,
    )
    return row["revision"] if row else source_revision


def forecast_for_hour(db, hour, active_revision=None):
    """Pick the active forecast for an hour, falling back to an old release."""
    if active_revision is None:
        active_revision = get_active_revision(db)

    rows = db.all(
        """
        SELECT p.revision, p.hour, p.headroom_lpm, r.state AS release_state
          FROM flow_forecast p
          LEFT JOIN forecast_releases r ON r.revision = p.revision
         WHERE p.hour = %s
         ORDER BY p.revision DESC
        """,
        (hour,),
    )
    usable = [
        row for row in rows
        if row["release_state"] not in BLOCKED_STATES
    ]
    for row in usable:
        if row["revision"] == active_revision:
            return row
    return usable[0] if usable else None
