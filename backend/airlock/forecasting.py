from datetime import timedelta

from airlock.models import BudgetState
from airlock.smoothing import fit
from airlock.telemetry import check_series, control, readings
from infra.db import tx


def store_fit(db, revision, rows):
    horizon, error = fit([row["headroom_lpm"] for row in rows])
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
    return len(horizon)


def calculate(payload):
    revision = payload["revision"]
    with tx() as db:
        if control(db, lock=True) != revision:
            return {"stale": True}
        rows = readings(db)
        check_series(rows)
    with tx() as db:
        if control(db, lock=True) != revision:
            return {"stale": True}
        hours = store_fit(db, revision, rows)
    return {"stale": False, "revision": revision, "hours": hours}


def load_at(db, hour):
    return db.all(
        """SELECT d.code, d.circuit_code, h.reserved_lpm FROM dispatched_hours h
           JOIN dispatches d ON d.code = h.dispatch_code
           WHERE d.state = 'published' AND h.hour = %s ORDER BY d.code""",
        (hour,),
    )


def current_forecast(db):
    revision = control(db, lock=True)
    model = db.one("SELECT * FROM flow_fits WHERE revision = %s", (revision,))
    points = db.all("SELECT * FROM flow_forecast WHERE revision = %s ORDER BY hour", (revision,))
    for point in points:
        bookings = load_at(db, point["hour"])
        point["booked_lpm"] = sum(item["reserved_lpm"] for item in bookings)
        point["free_lpm"] = max(0, point["headroom_lpm"] - point["booked_lpm"])
        point["budget"] = BudgetState.AVAILABLE if point["free_lpm"] else BudgetState.EXHAUSTED
        point["bookings"] = bookings
    return {"revision": revision, "model": model, "points": points}
