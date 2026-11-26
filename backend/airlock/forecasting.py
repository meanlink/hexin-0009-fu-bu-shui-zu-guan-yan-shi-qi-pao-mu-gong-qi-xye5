from datetime import timedelta

from airlock.models import BudgetState
from airlock.smoothing import (
    backtest,
    compare_methods,
    evaluate_methods,
    fit,
    fit_adjusted,
)
from airlock.telemetry import check_series, control, readings
from airlock.versions import (
    activate_revision,
    get_active_revision,
    preferred_revision,
)
from infra.db import tx


def _insert_horizon(db, revision, rows, horizon, error):
    last = rows[-1]["hour"]
    db.execute(
        """INSERT INTO flow_fits(revision, observed_through, count, holdover_rmse)
           VALUES (%s,%s,%s,%s) ON CONFLICT (revision) DO NOTHING""",
        (revision, last, len(rows), error),
    )
    for offset, cap in enumerate(horizon, 1):
        db.execute(
            """INSERT INTO flow_forecast(revision,hour,headroom_lpm) VALUES (%s,%s,%s)
               ON CONFLICT (revision,hour) DO NOTHING""",
            (revision, last + timedelta(hours=offset), cap),
        )


def store_fit(db, revision, rows):
    """Original Holt-Winters storage entry point, kept for seed/tests."""
    horizon, error = fit([row["headroom_lpm"] for row in rows])
    _insert_horizon(db, revision, rows, horizon, error)
    return len(horizon)


def store_selected_fit(db, revision, rows, evaluation):
    """Store the backtest-selected horizon and atomically switch to it."""
    _insert_horizon(
        db, revision, rows, evaluation["forecast"], evaluation["holdover_rmse"],
    )
    activate_revision(db, revision, evaluation)
    return len(evaluation["forecast"])


store_evaluated_fit = store_selected_fit


def calculate(payload):
    revision = payload["revision"]
    with tx() as db:
        if control(db, lock=True) != revision:
            return {"stale": True}
        rows = readings(db)
        check_series(rows)

    evaluation = evaluate_methods([row["headroom_lpm"] for row in rows])

    with tx() as db:
        if control(db, lock=True) != revision:
            # A source update voids an unpublished calculation for this rev.
            from airlock.versions import release_state, mark_trials_stale
            if release_state(db, revision) == "trial":
                mark_trials_stale(db)
            return {"stale": True}
        hours = store_selected_fit(db, revision, rows, evaluation)
        active_revision = get_active_revision(db)
    return {
        "stale": False,
        "revision": revision,
        "hours": hours,
        "active_revision": active_revision,
        "selected": evaluation["selected"],
        "winner": evaluation["winner"],
        "selected_method": evaluation["selected_method"],
        "use_new_method": evaluation["use_new_method"],
        "origin_count": evaluation["origin_count"],
        "observations": evaluation["observations"],
        "adjustment_lpm": evaluation["overprediction_adjustment_lpm"],
        "old_overestimates": evaluation["old"]["overestimates"],
        "new_overestimates": evaluation["new"]["overestimates"],
        "old_mae": evaluation["old"]["mae"],
        "new_mae": evaluation["new"]["mae"],
        "backtest": evaluation,
    }


def load_at(db, hour):
    return db.all(
        """SELECT d.code, d.circuit_code, h.reserved_lpm FROM dispatched_hours h
           JOIN dispatches d ON d.code = h.dispatch_code
           WHERE d.state = 'published' AND h.hour = %s ORDER BY d.code""",
        (hour,),
    )


def current_forecast(db):
    source_revision = control(db)
    revision = preferred_revision(db, source_revision)
    active_revision = get_active_revision(db)
    model = db.one("SELECT * FROM flow_fits WHERE revision = %s", (revision,))
    release = db.one(
        "SELECT * FROM forecast_releases WHERE revision = %s", (revision,)
    )
    points = db.all("SELECT * FROM flow_forecast WHERE revision = %s ORDER BY hour", (revision,))
    for point in points:
        bookings = load_at(db, point["hour"])
        booked = sum(item["reserved_lpm"] for item in bookings)
        capacity = point["headroom_lpm"]
        free = max(0, capacity - booked)
        point["booked_lpm"] = booked
        point["reserved_lpm"] = booked
        point["total_reserved_lpm"] = booked
        point["free_lpm"] = free
        point["available_lpm"] = free
        point["remaining_lpm"] = free
        point["balance_lpm"] = capacity - booked
        point["overbooked_lpm"] = max(0, booked - capacity)
        point["overbooked"] = booked > capacity
        point["over_quota"] = booked > capacity
        point["paused"] = free <= 0
        point["signable"] = not point["paused"]
        point["budget"] = BudgetState.AVAILABLE if free else BudgetState.EXHAUSTED
        point["bookings"] = bookings

    selection = None
    if release:
        selection = {
            "state": release["state"],
            "selected_method": release["selected_method"],
            "use_new_method": bool(release["use_new_method"]),
            "origin_count": release["origin_count"],
            "observations": release["observation_count"],
            "adjustment_lpm": release["adjustment_lpm"],
            "old_overestimates": release["old_overestimate_count"],
            "new_overestimates": release["new_overestimate_count"],
            "old_mae": release["old_mae"],
            "new_mae": release["new_mae"],
            "reason": release["selection_reason"],
        }
    return {
        # `revision` remains the forecast version whose points are returned.
        "revision": revision,
        "active_revision": active_revision if active_revision is not None else revision,
        "source_revision": source_revision,
        "data_revision": source_revision,
        "model": model,
        "release": release,
        "selection": selection,
        "method": release["selected_method"] if release else "holt_winters",
        "points": points,
    }
